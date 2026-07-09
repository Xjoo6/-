import json
from datetime import datetime

from extensions import db
from models import (
    AbnormalRecord,
    CheckLocation,
    GroupMember,
    InspectionAssignment,
    InspectionResult,
    InspectionTask,
    Person,
    Template,
    TemplateCheckItem,
    WorkGroup,
)


def _inspection_people(payload):
    selection_type = payload.get("selection_type", "category")
    query = Person.query.filter_by(status="enabled")
    if selection_type == "category" and payload.get("category_id"):
        query = query.filter_by(category_id=payload.get("category_id"))
    elif selection_type == "group":
        group_id = payload.get("group_id")
        group = WorkGroup.query.get(group_id)
        if not group or group.status != "enabled":
            return []
        ids = [m.person_id for m in GroupMember.query.filter_by(group_id=group_id).all()]
        query = query.filter(Person.id.in_(ids))
    elif selection_type == "manual":
        person_ids = payload.get("person_ids", [])
        if not person_ids:
            return []
        query = query.filter(Person.id.in_(person_ids))
    elif selection_type != "category":
        return []
    people = query.all()
    order_ids = []
    for value in payload.get("person_order_ids", []) or []:
        try:
            order_ids.append(int(value))
        except (TypeError, ValueError):
            continue
    if not order_ids:
        return people
    order_index = {person_id: index for index, person_id in enumerate(order_ids)}
    return sorted(people, key=lambda person: (order_index.get(person.id, len(order_index)), person.id))


def _inspection_locations(payload):
    query = CheckLocation.query.filter_by(status="enabled")
    if payload.get("building"):
        query = query.filter_by(building=payload["building"])
    if payload.get("floor"):
        query = query.filter_by(floor=payload["floor"])
    if payload.get("location_type"):
        query = query.filter_by(location_type=payload["location_type"])
    if payload.get("location_ids"):
        query = query.filter(CheckLocation.id.in_(payload["location_ids"]))
    return query.order_by(CheckLocation.building, CheckLocation.floor, CheckLocation.location_name).all()


def _normalize_result_value(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return "、".join(str(item).strip() for item in value if str(item).strip())
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value).strip()


def _is_abnormal_value(value):
    text = _normalize_result_value(value).lower()
    if not text:
        return False
    abnormal_values = {"异常", "否", "不正常", "false", "fail", "failed"}
    parts = [part.strip() for part in text.replace("，", ",").replace("、", ",").replace("；", ",").replace(";", ",").split(",")]
    return any(part in abnormal_values for part in parts) or text in abnormal_values


def generate_inspection_task(payload, operator_id=None):
    template = Template.query.get(payload.get("template_id"))
    if not template or template.template_type != "inspection":
        raise ValueError("巡检模板不存在")
    people = _inspection_people(payload)
    locations = _inspection_locations(payload)
    if not people:
        raise ValueError("没有识别到可用巡检人员，请检查参与方式：按部门需选择有人员的部门，按小组需选择有成员且启用的小组，指定人员需至少选择一个可用人员。")
    if not locations:
        raise ValueError("没有可用巡检地点")

    task = InspectionTask(
        task_name=payload.get("task_name") or f"{template.template_name}巡检",
        template_id=template.id,
        location_range=json.dumps(payload.get("location_range", payload), ensure_ascii=False),
        group_id=payload.get("group_id"),
        category_id=payload.get("category_id"),
        status="open",
        created_by=operator_id,
    )
    db.session.add(task)
    db.session.flush()

    assignments = []
    per_person = len(locations) // len(people)
    extra = len(locations) % len(people)
    person_plan = []
    for index, person in enumerate(people):
        person_plan.extend([person] * (per_person + (1 if index < extra else 0)))
    for index, location in enumerate(locations):
        person = person_plan[index]
        assignment = InspectionAssignment(
            inspection_task_id=task.id,
            location_id=location.id,
            person_id=person.id,
        )
        db.session.add(assignment)
        assignments.append(assignment)

    db.session.commit()
    return {"task": task.to_dict(), "assignments": [item.to_dict() for item in assignments]}


def submit_inspection_result(task_id, payload):
    person_id = payload.get("person_id")
    location_id = payload.get("location_id")
    if not person_id or not location_id:
        raise ValueError("缺少巡检人员或巡检地点，不能提交巡检结果")
    results = payload.get("results", [])
    if not isinstance(results, list):
        results = []
    special_note = str(payload.get("special_note") or "").strip()
    special_image_url = _normalize_result_value(payload.get("special_image_url"))
    created_results = []
    abnormal_records = []
    AbnormalRecord.query.filter_by(
        inspection_task_id=task_id,
        location_id=location_id,
        person_id=person_id,
    ).delete(synchronize_session=False)

    for item in results:
        check_item_id = item.get("check_item_id")
        if not check_item_id:
            continue
        check_item = TemplateCheckItem.query.get(check_item_id)
        result_value = _normalize_result_value(item.get("result_value"))
        remark = _normalize_result_value(item.get("remark"))
        image_url = _normalize_result_value(item.get("image_url"))
        result = InspectionResult.query.filter_by(
            inspection_task_id=task_id,
            location_id=location_id,
            person_id=person_id,
            check_item_id=check_item_id,
        ).first()
        if not result:
            result = InspectionResult(
                inspection_task_id=task_id,
                location_id=location_id,
                person_id=person_id,
                check_item_id=check_item_id,
            )
            db.session.add(result)
        result.result_value = result_value
        result.remark = remark
        result.image_url = image_url
        result.submitted_at = datetime.utcnow()
        created_results.append(result)

        if _is_abnormal_value(result_value):
            abnormal = AbnormalRecord(
                inspection_task_id=task_id,
                location_id=location_id,
                person_id=person_id,
                check_item_name=check_item.item_name if check_item else item.get("check_item_name"),
                abnormal_desc=remark or result_value,
                image_url=image_url,
                process_status="pending",
            )
            db.session.add(abnormal)
            abnormal_records.append(abnormal)

    assignment = InspectionAssignment.query.filter_by(
        inspection_task_id=task_id,
        location_id=location_id,
        person_id=person_id,
    ).first()
    if assignment:
        assignment.status = "submitted"
        assignment.special_note = special_note
        assignment.special_image_url = special_image_url
        assignment.submitted_at = datetime.utcnow()

    if special_note or special_image_url:
        abnormal = AbnormalRecord(
            inspection_task_id=task_id,
            location_id=location_id,
            person_id=person_id,
            check_item_name="特殊情况",
            abnormal_desc=special_note or "成员上传了特殊情况图片",
            image_url=special_image_url,
            process_status="pending",
        )
        db.session.add(abnormal)
        abnormal_records.append(abnormal)

    db.session.commit()
    return {
        "results": [item.to_dict() for item in created_results],
        "abnormal_records": [item.to_dict() for item in abnormal_records],
    }
