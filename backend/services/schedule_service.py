import json
from collections import defaultdict
from datetime import datetime, timedelta

from extensions import db
from models import (
    AiScheduleLog,
    GroupMember,
    Person,
    ScheduleGenerationConfig,
    ScheduleResult,
    ScheduleTask,
    Template,
    TemplateItem,
    WorkGroup,
)
from services.class_schedule_service import has_class_conflict
from services.ai_service import ai_configured, chat_json
from utils.model import json_dumps, json_loads


SPECIAL_TASK_TYPES = {"安检", "视频监考", "设备检查"}


def _parse_date(value):
    if not value:
        return None
    if hasattr(value, "year"):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


def _candidate_people(payload):
    selection_type = payload.get("selection_type", "category")
    query = Person.query.filter(Person.status == "enabled")

    if selection_type == "category":
        category_id = payload.get("category_id")
        if category_id:
            query = query.filter(Person.category_id == category_id)
    elif selection_type == "group":
        group_id = payload.get("group_id")
        group = WorkGroup.query.get(group_id)
        if not group or group.status != "enabled":
            return []
        person_ids = [m.person_id for m in GroupMember.query.filter_by(group_id=group_id).all()]
        query = query.filter(Person.id.in_(person_ids))
    elif selection_type == "manual":
        person_ids = payload.get("person_ids", [])
        query = query.filter(Person.id.in_(person_ids))
    else:
        return []

    return query.all()


def _task_count_map(person_ids):
    if not person_ids:
        return {}
    rows = (
        db.session.query(ScheduleResult.person_id, db.func.count(ScheduleResult.id))
        .filter(ScheduleResult.person_id.in_(person_ids), ScheduleResult.person_id.isnot(None))
        .filter(ScheduleResult.status == "published")
        .group_by(ScheduleResult.person_id)
        .all()
    )
    return {person_id: count for person_id, count in rows}


def _fits_task_type(person, required_type, allow_flexible=True):
    if not required_type:
        return True, None
    task_types = set(json_loads(person.task_types))
    if required_type in task_types:
        return True, None
    if allow_flexible and required_type not in SPECIAL_TASK_TYPES and "听安排" in task_types:
        return True, "听安排补位"
    return False, "任务类型不匹配"


def _same_slot_key(date, weekday, time_slot, start_section, end_section):
    return (
        date.isoformat() if date else "",
        weekday or "",
        time_slot or "",
        start_section or "",
        end_section or "",
    )


def _person_id_set(payload, key):
    return {int(item) for item in payload.get(key, []) if item}


def _bool_value(value):
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"1", "true", "yes", "y", "是", "on"}


def _date_key(date, weekday):
    return date.isoformat() if date else f"weekday:{weekday or ''}"


def _item_date(item, start_date):
    if item.date:
        return item.date
    if start_date and item.weekday:
        return start_date + timedelta(days=int(item.weekday) - 1)
    return start_date


def _is_evening_slot(item):
    text = item.time_slot or ""
    return "晚" in text or (item.start_section is not None and item.start_section >= 11)


def _has_continuous_slot(existing_slots, start_section, end_section):
    if start_section is None or end_section is None:
        return False
    for old_start, old_end in existing_slots:
        if old_start is None or old_end is None:
            continue
        if old_end + 1 == start_section or end_section + 1 == old_start:
            return True
    return False


def _conflict_pressure_map(candidates, items, semester=None, week_no=None):
    pressure = defaultdict(int)
    for person in candidates:
        for item in items:
            if has_class_conflict(person.id, item.weekday, item.start_section, item.end_section, semester=semester, week_no=week_no):
                pressure[person.id] += 1
    return pressure


def _save_generation_config(task_id, schedule_mode, payload, operator_id=None):
    db.session.add(ScheduleGenerationConfig(
        task_id=task_id,
        schedule_mode=schedule_mode,
        payload=json_dumps(payload),
        created_by=operator_id,
    ))


def _schedule_scope(task_id):
    config = (
        ScheduleGenerationConfig.query
        .filter_by(task_id=task_id)
        .order_by(ScheduleGenerationConfig.id.desc())
        .first()
    )
    payload = json_loads(config.payload, {}) if config else {}
    return payload.get("semester"), payload.get("week_no")


def _template_item_order_query(query):
    return query.order_by(
        db.func.coalesce(TemplateItem.weekday, 99).asc(),
        db.func.coalesce(TemplateItem.start_section, 99).asc(),
        db.func.coalesce(TemplateItem.end_section, 99).asc(),
        TemplateItem.sort_order.asc(),
        TemplateItem.id.asc(),
    )


def generate_rule_schedule(payload, operator_id=None, schedule_mode="rule", save_config=True):
    template = Template.query.get(payload.get("template_id"))
    if not template:
        raise ValueError("模板不存在")
    if template.status != "enabled":
        raise ValueError("模板已停用，不能生成排班")
    if template.template_type == "work":
        raise ValueError("工作安排模板只能使用人工排班")

    candidates = _candidate_people(payload)
    if not candidates:
        raise ValueError("没有识别到可参与排班的候选人员，请检查参与方式：按部门需选择有人员的部门，按小组需选择有成员且启用的小组，指定人员需至少选择一个可用人员。")
    person_ids = [person.id for person in candidates]
    base_counts = _task_count_map(person_ids)
    new_counts = defaultdict(int)
    daily_counts = defaultdict(int)
    daily_slots = defaultdict(list)
    occupied = set()
    excluded_person_ids = _person_id_set(payload, "excluded_person_ids")
    preferred_person_ids = _person_id_set(payload, "preferred_person_ids")
    evening_excluded_person_ids = _person_id_set(payload, "evening_excluded_person_ids")
    max_daily_count = int(payload.get("max_daily_count") or 0)
    avoid_continuous = _bool_value(payload.get("avoid_continuous_sections", False))
    strict_class_conflict = _bool_value(payload.get("strict_class_conflict", True))
    balance_assignments = _bool_value(payload.get("balance_assignments", True))
    skip_when_no_available = _bool_value(payload.get("skip_when_no_available", True))
    prefer_busy_people = _bool_value(payload.get("prefer_busy_people", True))
    schedule_semester = payload.get("semester")
    schedule_week_no = payload.get("week_no")

    task = ScheduleTask(
        task_name=payload.get("task_name") or f"{template.template_name}排班",
        template_id=template.id,
        task_type=template.template_type,
        schedule_mode=schedule_mode,
        start_date=_parse_date(payload.get("start_date")),
        end_date=_parse_date(payload.get("end_date")),
        status="generated",
        created_by=operator_id,
    )
    db.session.add(task)
    db.session.flush()
    if save_config:
        _save_generation_config(task.id, schedule_mode, payload, operator_id)

    items = (
        _template_item_order_query(TemplateItem.query.filter_by(template_id=template.id))
        .all()
    )
    if not items:
        raise ValueError("该模板没有排班任务项，请选择工作安排/值班表模板，或先在模板管理中添加时间段、岗位和需要人数。巡检模板请到巡检任务页面生成。")

    conflict_pressure = _conflict_pressure_map(candidates, items, semester=schedule_semester, week_no=schedule_week_no)
    results = []
    conflicts = []
    for item in items:
        required = item.required_task_type
        need_people = item.need_people or 1
        date = _item_date(item, task.start_date)
        slot_key = _same_slot_key(date, item.weekday, item.time_slot, item.start_section, item.end_section)
        day_key = _date_key(date, item.weekday)

        available = []
        unavailable_reasons = []
        for person in candidates:
            if person.id in excluded_person_ids:
                unavailable_reasons.append((person.name, "指定排除人员"))
                continue
            if _is_evening_slot(item) and person.id in evening_excluded_person_ids:
                unavailable_reasons.append((person.name, "晚自习排除人员"))
                continue
            if max_daily_count and daily_counts[(person.id, day_key)] >= max_daily_count:
                unavailable_reasons.append((person.name, "超过每日最大次数"))
                continue
            if avoid_continuous and _has_continuous_slot(daily_slots[(person.id, day_key)], item.start_section, item.end_section):
                unavailable_reasons.append((person.name, "避免同日连续节次"))
                continue
            if person.max_task_count is not None and base_counts.get(person.id, 0) + new_counts[person.id] >= person.max_task_count:
                unavailable_reasons.append((person.name, "超过最大任务次数"))
                continue
            if strict_class_conflict and has_class_conflict(
                person.id,
                item.weekday,
                item.start_section,
                item.end_section,
                semester=schedule_semester,
                week_no=schedule_week_no,
            ):
                unavailable_reasons.append((person.name, "该人员当前时间有课，不能安排"))
                continue
            if (person.id, slot_key) in occupied:
                unavailable_reasons.append((person.name, "时间冲突"))
                continue
            fits, reason = _fits_task_type(person, required)
            if not fits:
                unavailable_reasons.append((person.name, reason))
                continue
            available.append(person)

        def candidate_sort_key(person):
            total_count = base_counts.get(person.id, 0) + new_counts[person.id]
            if balance_assignments:
                return (
                    0 if person.id in preferred_person_ids else 1,
                    total_count,
                    daily_counts[(person.id, day_key)],
                    -conflict_pressure.get(person.id, 0) if prefer_busy_people else 0,
                    person.id,
                )
            return (
                0 if person.id in preferred_person_ids else 1,
                -conflict_pressure.get(person.id, 0) if prefer_busy_people else 0,
                total_count,
                person.id,
            )

        available.sort(key=candidate_sort_key)
        selected = available[:need_people]

        for person in selected:
            occupied.add((person.id, slot_key))
            new_counts[person.id] += 1
            daily_counts[(person.id, day_key)] += 1
            daily_slots[(person.id, day_key)].append((item.start_section, item.end_section))
            result = ScheduleResult(
                task_id=task.id,
                date=date,
                weekday=item.weekday,
                time_slot=item.time_slot,
                start_section=item.start_section,
                end_section=item.end_section,
                position_name=item.item_name,
                person_id=person.id,
                phone=person.phone,
                conflict_status="normal",
                remark=item.remark,
                status="draft",
            )
            db.session.add(result)
            results.append(result)

        vacant_count = need_people - len(selected)
        for _ in range(vacant_count):
            reason = "无人可排，按规则保持空缺" if skip_when_no_available else "候选人员不足"
            if unavailable_reasons:
                reason = "；".join([f"{name}:{why}" for name, why in unavailable_reasons[:5]])
            result = ScheduleResult(
                task_id=task.id,
                date=date,
                weekday=item.weekday,
                time_slot=item.time_slot,
                start_section=item.start_section,
                end_section=item.end_section,
                position_name=item.item_name,
                conflict_status="vacant",
                conflict_reason=reason,
                remark=item.remark,
                status="draft",
            )
            db.session.add(result)
            results.append(result)

    db.session.commit()
    return {
        "task": task.to_dict(),
        "results": [result.to_dict() for result in results],
        "conflicts": conflicts,
    }


def check_schedule_conflicts(task_id):
    results = ScheduleResult.query.filter_by(task_id=task_id).all()
    semester, week_no = _schedule_scope(task_id)
    seen = set()
    conflicts = []
    person_counts = defaultdict(int)

    for result in results:
        if result.person_id:
            person_counts[result.person_id] += 1

    for result in results:
        reasons = []
        if not result.person_id:
            result.conflict_status = "vacant"
            result.conflict_reason = result.conflict_reason or "存在空缺岗位"
            continue
        else:
            person = result.person
            slot_key = _same_slot_key(result.date, result.weekday, result.time_slot, result.start_section, result.end_section)
            if (result.person_id, slot_key) in seen:
                reasons.append("时间冲突")
            seen.add((result.person_id, slot_key))
            if not person or person.status != "enabled":
                reasons.append("已停用人员不能被安排")
            if has_class_conflict(
                result.person_id,
                result.weekday,
                result.start_section,
                result.end_section,
                semester=semester,
                week_no=week_no,
            ):
                reasons.append("该人员当前时间有课，不能安排")
            if person and person.max_task_count is not None and person_counts[result.person_id] > person.max_task_count:
                reasons.append("超过最大任务次数")

        result.conflict_status = "conflict" if reasons else "normal"
        result.conflict_reason = "；".join(reasons) if reasons else None
        if reasons:
            conflicts.append(result.to_dict())

    db.session.commit()
    return conflicts


def generate_ai_schedule(payload, operator_id=None, fill=False):
    template = Template.query.get(payload.get("template_id"))
    if not template:
        raise ValueError("模板不存在")
    if template.status != "enabled":
        raise ValueError("模板已停用，不能生成排班")
    if template.template_type == "work":
        raise ValueError("工作安排模板只能使用人工排班")

    candidates = _candidate_people(payload)
    items = (
        _template_item_order_query(TemplateItem.query.filter_by(template_id=template.id))
        .all()
    )
    if not items:
        raise ValueError("该模板没有排班任务项，请选择工作安排/值班表模板，或先在模板管理中添加时间段、岗位和需要人数。巡检模板请到巡检任务页面生成。")
    item_payload = [
        {
            "item_id": item.id,
            "item_name": item.item_name,
            "weekday": item.weekday,
            "time_slot": item.time_slot,
            "start_section": item.start_section,
            "end_section": item.end_section,
            "need_people": item.need_people or 1,
            "required_task_type": item.required_task_type,
            "remark": item.remark,
        }
        for item in items
    ]
    people_payload = [
        {
            "person_id": person.id,
            "name": person.name,
            "phone": person.phone,
            "task_types": json_loads(person.task_types),
            "max_task_count": person.max_task_count,
            "current_task_count": _task_count_map([person.id]).get(person.id, 0),
        }
        for person in candidates
    ]
    messages = [
        {
            "role": "system",
            "content": (
                "你是校园排班助手。请根据岗位、候选人员、课表避让要求和管理员特殊要求生成排班建议。"
                "只返回 JSON：{\"assignments\":[{\"item_id\":数字,\"person_ids\":[数字]}]}。"
                "每个岗位的 person_ids 数量尽量等于 need_people；不要编造不存在的 person_id；"
                "特殊岗位优先匹配 task_types；尽量平均分配。"
            ),
        },
        {
            "role": "user",
            "content": json.dumps({
                "template": {"id": template.id, "name": template.template_name, "type": template.template_type},
                "items": item_payload,
                "candidates": people_payload,
                "rules": {
                    "selection_type": payload.get("selection_type"),
                    "semester": payload.get("semester"),
                    "week_no": payload.get("week_no"),
                    "special_requirements": payload.get("special_requirements"),
                    "max_daily_count": payload.get("max_daily_count"),
                    "avoid_continuous_sections": payload.get("avoid_continuous_sections"),
                    "strict_class_conflict": payload.get("strict_class_conflict", True),
                    "balance_assignments": payload.get("balance_assignments", True),
                    "skip_when_no_available": payload.get("skip_when_no_available", True),
                    "prefer_busy_people": payload.get("prefer_busy_people", True),
                    "excluded_person_ids": payload.get("excluded_person_ids", []),
                    "preferred_person_ids": payload.get("preferred_person_ids", []),
                    "evening_excluded_person_ids": payload.get("evening_excluded_person_ids", []),
                },
            }, ensure_ascii=False),
        },
    ]
    ai_result = chat_json(messages)
    if not ai_result:
        mode = "ai_fill" if fill else "ai"
        return generate_rule_schedule(payload, operator_id=operator_id, schedule_mode=mode)

    assignment_map = {}
    for item in ai_result.get("assignments", []):
        if isinstance(item, dict) and item.get("item_id"):
            assignment_map[int(item["item_id"])] = [int(pid) for pid in item.get("person_ids", []) if pid]

    person_map = {person.id: person for person in candidates}
    mode = "ai_fill" if fill else "ai"
    task = ScheduleTask(
        task_name=payload.get("task_name") or f"{template.template_name}AI排班",
        template_id=template.id,
        task_type=template.template_type,
        schedule_mode=mode,
        start_date=_parse_date(payload.get("start_date")),
        end_date=_parse_date(payload.get("end_date")),
        status="generated",
        created_by=operator_id,
    )
    db.session.add(task)
    db.session.flush()
    _save_generation_config(task.id, mode, payload, operator_id)

    results = []
    for item in items:
        need_people = item.need_people or 1
        picked_ids = assignment_map.get(item.id, [])[:need_people]
        date = _item_date(item, task.start_date)
        for person_id in picked_ids:
            person = person_map.get(person_id)
            if not person:
                continue
            result = ScheduleResult(
                task_id=task.id,
                date=date,
                weekday=item.weekday,
                time_slot=item.time_slot,
                start_section=item.start_section,
                end_section=item.end_section,
                position_name=item.item_name,
                person_id=person.id,
                phone=person.phone,
                conflict_status="normal",
                remark=item.remark,
                status="draft",
            )
            db.session.add(result)
            results.append(result)
        for _ in range(max(need_people - len(picked_ids), 0)):
            result = ScheduleResult(
                task_id=task.id,
                date=date,
                weekday=item.weekday,
                time_slot=item.time_slot,
                start_section=item.start_section,
                end_section=item.end_section,
                position_name=item.item_name,
                conflict_status="vacant",
                conflict_reason="AI未补齐该岗位人员",
                remark=item.remark,
                status="draft",
            )
            db.session.add(result)
            results.append(result)

    db.session.add(AiScheduleLog(
        schedule_type=mode,
        template_id=template.id,
        input_prompt=json.dumps(messages, ensure_ascii=False),
        ai_result=json.dumps(ai_result, ensure_ascii=False),
        operator_id=operator_id,
        status="draft",
    ))
    db.session.commit()
    conflicts = check_schedule_conflicts(task.id)
    return {
        "task": task.to_dict(),
        "results": [result.to_dict() for result in ScheduleResult.query.filter_by(task_id=task.id).all()],
        "conflicts": conflicts,
        "ai_result": ai_result,
    }


def mock_ai_schedule(payload, operator_id=None, fill=False):
    if ai_configured():
        return generate_ai_schedule(payload, operator_id=operator_id, fill=fill)
    prompt = {
        "template_id": payload.get("template_id"),
        "selection_type": payload.get("selection_type"),
        "special_requirements": payload.get("special_requirements"),
        "mode": "ai_fill" if fill else "ai",
    }
    log = AiScheduleLog(
        schedule_type="ai_fill" if fill else "ai",
        template_id=payload.get("template_id"),
        input_prompt=json.dumps(prompt, ensure_ascii=False),
        ai_result="当前为模拟AI结果：实际排班由规则引擎生成，后续可替换为真实AI接口。",
        operator_id=operator_id,
        status="draft",
    )
    db.session.add(log)
    db.session.commit()
    return generate_rule_schedule(payload, operator_id=operator_id, schedule_mode="ai_fill" if fill else "ai")
