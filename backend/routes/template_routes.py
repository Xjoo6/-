from datetime import datetime

from flask import Blueprint, current_app, request
from openpyxl import Workbook

from extensions import db
from models import (
    AbnormalRecord,
    AiScheduleLog,
    InspectionAssignment,
    InspectionResult,
    InspectionTask,
    ScheduleTask,
    Template,
    TemplateCheckItem,
    TemplateItem,
)
from services.export_service import (
    exports_dir,
    pick,
    read_workbook_sheets,
    send_export_file,
    style_workbook,
    timestamp_name,
)
from services.log_service import write_operation, write_sync
from utils.model import json_dumps, json_loads
from utils.response import fail, ok, page_result


bp = Blueprint("templates", __name__, url_prefix="/api")


DEFAULT_DUTY_CONFIG = {
    "title": "1214值班表 第20周",
    "corner_header": "",
    "row_header": "时间",
    "side_header": "联系方式",
    "show_contacts": True,
    "columns": [
        {"id": "weekday-1", "label": "星期一", "weekday": 1},
        {"id": "weekday-2", "label": "星期二", "weekday": 2},
        {"id": "weekday-3", "label": "星期三", "weekday": 3},
        {"id": "weekday-4", "label": "星期四", "weekday": 4},
        {"id": "weekday-5", "label": "星期五", "weekday": 5},
    ],
    "rows": [
        {"id": "slot-1", "group": "上午", "label": "第一二节", "time_slot": "第一二节", "start_section": 1, "end_section": 2, "need_people": 1, "position_name": "值班"},
        {"id": "slot-2", "group": "上午", "label": "第三四节", "time_slot": "第三四节", "start_section": 3, "end_section": 4, "need_people": 1, "position_name": "值班"},
        {"id": "slot-3", "group": "下午", "label": "第七八节", "time_slot": "第七八节", "start_section": 7, "end_section": 8, "need_people": 1, "position_name": "值班"},
        {"id": "slot-4", "group": "下午", "label": "第九十节", "time_slot": "第九十节", "start_section": 9, "end_section": 10, "need_people": 1, "position_name": "值班"},
    ],
    "cells": {},
}


DEFAULT_WORK_CONTENT = (
    "门外:小物品放置处贴纸，一张大桌子或两张小桌子，每四个考场放张椅子；\n"
    "室内:黑板右边是考试安排海报，左边是考场注意事项贴纸；\n"
    "考号标签贴到桌子左上角"
)


DEFAULT_WORK_CONFIG = {
    "title": "四六级考场布置安排",
    "columns": [
        {"id": "col-time", "label": "时间段", "width": 120},
        {"id": "col-group", "label": "组-人员", "width": 180},
        {"id": "col-task", "label": "教室号", "width": 120},
        {"id": "col-content", "label": "布置内容", "width": 320},
    ],
    "rows": [
        {"id": "row-1", "cells": {"col-time": "四级考场布置", "col-group": "第1组\n石楚雯、田泳、黄宇轩", "col-task": "3120", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-2", "cells": {"col-time": "四级考场布置", "col-group": "第1组\n石楚雯、田泳、黄宇轩", "col-task": "3122", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-3", "cells": {"col-time": "四级考场布置", "col-group": "第1组\n石楚雯、田泳、黄宇轩", "col-task": "3124", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-4", "cells": {"col-time": "四级考场布置", "col-group": "第2组\n李佳鑫、邓定达、赵雨希", "col-task": "3205", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-5", "cells": {"col-time": "四级考场布置", "col-group": "第2组\n李佳鑫、邓定达、赵雨希", "col-task": "3206", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-6", "cells": {"col-time": "六级考场布置", "col-group": "第1组\n石楚雯、田泳、黄宇轩", "col-task": "3214", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-7", "cells": {"col-time": "六级考场布置", "col-group": "第1组\n石楚雯、田泳、黄宇轩", "col-task": "3215", "col-content": DEFAULT_WORK_CONTENT}},
        {"id": "row-8", "cells": {"col-time": "考务室布置", "col-group": "教师考务室\n杨浩、易云鑫、杨一凡", "col-task": "教师考务室\n杨浩", "col-content": "3128 / 3130"}},
    ],
    "merges": [],
}


# New work templates start as a blank editable sheet.
DEFAULT_WORK_CONFIG = {
    "title": "",
    "columns": [
        {"id": "col-1", "label": "", "width": 160, "member_input": False},
    ],
    "rows": [
        {"id": "row-1", "cells": {"col-1": ""}},
    ],
    "merges": [],
}


def parse_date(value):
    if not value:
        return None
    if hasattr(value, "year"):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


def parse_int(value, default=None):
    if value is None or value == "":
        return default
    return int(float(value))


def parse_bool(value, default=False):
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "y", "是", "必填"}


def clone_default_duty_config():
    return json_loads(json_dumps(DEFAULT_DUTY_CONFIG), DEFAULT_DUTY_CONFIG)


def clone_default_work_config():
    return json_loads(json_dumps(DEFAULT_WORK_CONFIG), DEFAULT_WORK_CONFIG)


def duty_config_for(template):
    saved = json_loads(template.duty_config, None)
    if isinstance(saved, dict):
        return normalize_duty_config(saved)

    items = TemplateItem.query.filter_by(template_id=template.id).order_by(
        TemplateItem.sort_order,
        TemplateItem.id,
    ).all()
    if not items:
        return clone_default_duty_config()

    columns = {}
    rows = {}
    for item in items:
        weekday = item.weekday or 0
        columns.setdefault(weekday, {
            "id": f"weekday-{weekday}",
            "label": f"星期{weekday}" if weekday else "未指定",
            "weekday": weekday,
        })

        row_key = item.time_slot or f"{item.start_section or ''}-{item.end_section or ''}" or str(item.id)
        rows.setdefault(row_key, {
            "id": f"slot-{len(rows) + 1}",
            "group": "",
            "label": item.time_slot or row_key,
            "time_slot": item.time_slot or row_key,
            "start_section": item.start_section,
            "end_section": item.end_section,
            "need_people": item.need_people or 1,
            "position_name": item.item_name or "值班",
        })

    config = clone_default_duty_config()
    config["title"] = template.template_name
    config["columns"] = [columns[key] for key in sorted(columns)]
    config["rows"] = list(rows.values())
    config["cells"] = {}
    return normalize_duty_config(config)


def work_config_for(template):
    saved = json_loads(template.work_config, None)
    if isinstance(saved, dict):
        return normalize_work_config(saved)

    items = TemplateItem.query.filter_by(template_id=template.id).order_by(
        TemplateItem.sort_order,
        TemplateItem.id,
    ).all()
    if not items:
        return clone_default_work_config()

    config = clone_default_work_config()
    config["title"] = template.template_name
    config["time_slots"] = []
    config["groups"] = []
    config["tasks"] = []
    time_map = {}
    group_map = {}
    for item in items:
        time_label = item.time_slot or "工作安排"
        if time_label not in time_map:
            time_id = f"time-{len(time_map) + 1}"
            time_map[time_label] = time_id
            config["time_slots"].append({"id": time_id, "label": time_label})

        group_label = item.required_task_type or item.item_name or "工作小组"
        group_key = (time_label, group_label)
        if group_key not in group_map:
            group_id = f"group-{len(group_map) + 1}"
            group_map[group_key] = group_id
            config["groups"].append({
                "id": group_id,
                "time_slot_id": time_map[time_label],
                "name": group_label,
                "members": [],
                "content": item.remark or "",
            })

        config["tasks"].append({
            "id": f"task-{len(config['tasks']) + 1}",
            "group_id": group_map[group_key],
            "target": item.location_name or item.item_name or "",
            "assignee": "",
        })
    return normalize_work_config(config)


def normalize_duty_config(config):
    default = clone_default_duty_config()
    result = {
        "title": str(config.get("title") or default["title"]),
        "corner_header": str(config.get("corner_header") or ""),
        "row_header": str(config.get("row_header") or default["row_header"]),
        "side_header": str(config.get("side_header") or default["side_header"]),
        "show_contacts": parse_bool(config.get("show_contacts"), True),
        "columns": [],
        "rows": [],
        "cells": config.get("cells") if isinstance(config.get("cells"), dict) else {},
    }

    for index, column in enumerate(config.get("columns") or default["columns"], start=1):
        if not isinstance(column, dict):
            continue
        column_id = str(column.get("id") or f"weekday-{index}")
        weekday = parse_int(column.get("weekday"), index)
        result["columns"].append({
            "id": column_id,
            "label": str(column.get("label") or f"星期{index}"),
            "weekday": weekday,
        })

    for index, row in enumerate(config.get("rows") or default["rows"], start=1):
        if not isinstance(row, dict):
            continue
        row_id = str(row.get("id") or f"slot-{index}")
        label = str(row.get("label") or row.get("time_slot") or f"第{index}行")
        result["rows"].append({
            "id": row_id,
            "group": str(row.get("group") or ""),
            "label": label,
            "time_slot": str(row.get("time_slot") or label),
            "start_section": parse_int(row.get("start_section")),
            "end_section": parse_int(row.get("end_section")),
            "need_people": parse_int(row.get("need_people"), 1) or 1,
            "position_name": str(row.get("position_name") or "值班"),
        })

    if not result["columns"]:
        result["columns"] = default["columns"]
    if not result["rows"]:
        result["rows"] = default["rows"]
    return result


def normalize_work_config(config):
    default = clone_default_work_config()
    result = {
        "title": str(config.get("title") or default["title"]),
        "columns": [],
        "rows": [],
        "merges": [],
    }

    legacy_time_slots = []
    legacy_groups = []
    legacy_tasks = []

    for index, slot in enumerate(config.get("time_slots") or [], start=1):
        if not isinstance(slot, dict):
            continue
        slot_id = str(slot.get("id") or f"time-{index}")
        legacy_time_slots.append({
            "id": slot_id,
            "label": str(slot.get("label") or f"时间段{index}"),
        })

    time_ids = {item["id"] for item in legacy_time_slots}
    fallback_time_id = legacy_time_slots[0]["id"] if legacy_time_slots else "time-1"
    for index, group in enumerate(config.get("groups") or [], start=1):
        if not isinstance(group, dict):
            continue
        group_id = str(group.get("id") or f"group-{index}")
        members = group.get("members") or []
        if isinstance(members, str):
            members = [item.strip() for item in members.replace("、", ",").split(",") if item.strip()]
        time_slot_id = str(group.get("time_slot_id") or fallback_time_id)
        legacy_groups.append({
            "id": group_id,
            "time_slot_id": time_slot_id if time_slot_id in time_ids else fallback_time_id,
            "name": str(group.get("name") or f"第{index}组"),
            "members": [str(item) for item in members],
            "content": str(group.get("content") or ""),
        })

    group_ids = {item["id"] for item in legacy_groups}
    fallback_group_id = legacy_groups[0]["id"] if legacy_groups else "group-1"
    for index, task in enumerate(config.get("tasks") or [], start=1):
        if not isinstance(task, dict):
            continue
        group_id = str(task.get("group_id") or fallback_group_id)
        legacy_tasks.append({
            "id": str(task.get("id") or f"task-{index}"),
            "group_id": group_id if group_id in group_ids else fallback_group_id,
            "target": str(task.get("target") or ""),
            "assignee": str(task.get("assignee") or ""),
        })

    for index, column in enumerate(config.get("columns") or default["columns"], start=1):
        if not isinstance(column, dict):
            continue
        result["columns"].append({
            "id": str(column.get("id") or f"col-{index}"),
            "label": str(column.get("label") if column.get("label") is not None else f"列{index}"),
            "width": parse_int(column.get("width"), 140) or 140,
            "member_input": parse_bool(column.get("member_input"), False),
        })

    column_ids = {item["id"] for item in result["columns"]}
    for index, row in enumerate(config.get("rows") or [], start=1):
        if not isinstance(row, dict):
            continue
        cells = row.get("cells") if isinstance(row.get("cells"), dict) else {}
        result["rows"].append({
            "id": str(row.get("id") or f"row-{index}"),
            "cells": {column_id: str(cells.get(column_id) or "") for column_id in column_ids},
        })

    row_ids = {item["id"] for item in result["rows"]}
    for index, merge in enumerate(config.get("merges") or [], start=1):
        if not isinstance(merge, dict):
            continue
        row_id = str(merge.get("row_id") or "")
        column_id = str(merge.get("column_id") or "")
        if row_id not in row_ids or column_id not in column_ids:
            continue
        rowspan = max(parse_int(merge.get("rowspan"), 1) or 1, 1)
        colspan = max(parse_int(merge.get("colspan"), 1) or 1, 1)
        result["merges"].append({
            "id": str(merge.get("id") or f"merge-{index}"),
            "row_id": row_id,
            "column_id": column_id,
            "rowspan": rowspan,
            "colspan": colspan,
        })

    if not result["columns"]:
        result["columns"] = default["columns"]
    if not result["rows"]:
        legacy_role_by_label = {
            "时间段": "time",
            "组-人员": "group",
            "负责人/人员": "person",
            "教室号": "task",
            "任务地点/对象": "task",
            "布置内容": "content",
            "任务内容": "content",
            "备注": "remark",
            "人数": "people_count",
        }
        source_columns = config.get("columns") or []
        legacy_config = {
            "time_slots": legacy_time_slots,
            "groups": legacy_groups,
            "tasks": legacy_tasks,
            "columns": [
                {
                    **column,
                    "role": (
                        source_columns[index].get("role")
                        if index < len(source_columns) and isinstance(source_columns[index], dict)
                        else None
                    ) or legacy_role_by_label.get(column.get("label")),
                }
                for index, column in enumerate(result["columns"])
            ],
        }
        result["rows"] = build_work_rows_from_structured(legacy_config)
    if not result["rows"]:
        result["rows"] = default["rows"]
    return result


def build_work_rows_from_structured(config):
    time_slots = {item["id"]: item for item in config.get("time_slots", [])}
    groups = {item["id"]: item for item in config.get("groups", [])}
    role_columns = {item.get("role"): item.get("id") for item in config.get("columns", [])}
    rows = []
    for index, task in enumerate(config.get("tasks", []), start=1):
        group = groups.get(task.get("group_id"), {})
        time_slot = time_slots.get(group.get("time_slot_id"), {})
        group_text = "\n".join([
            group.get("name") or "",
            "、".join(group.get("members") or []),
        ]).strip()
        cells = {}
        values = {
            "time": time_slot.get("label") or "",
            "group": group_text,
            "person": task.get("assignee") or "",
            "task": task.get("target") or "",
            "content": group.get("content") or "",
            "remark": "",
        }
        for role, column_id in role_columns.items():
            cells[column_id] = values.get(role, "")
        rows.append({"id": f"row-{index}", "cells": cells})
    return rows


def sync_duty_template_items(template, config):
    TemplateItem.query.filter_by(template_id=template.id).delete()
    order = 1
    for column in config["columns"]:
        for row in config["rows"]:
            db.session.add(TemplateItem(
                template_id=template.id,
                item_name=row.get("position_name") or "值班",
                weekday=column.get("weekday"),
                time_slot=row.get("time_slot") or row.get("label"),
                start_section=row.get("start_section"),
                end_section=row.get("end_section"),
                need_people=row.get("need_people") or 1,
                required_task_type="值班",
                sort_order=order,
            ))
            order += 1


def clear_work_template_items(template):
    TemplateItem.query.filter_by(template_id=template.id).delete()


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.get("/templates")
def list_templates():
    query = Template.query.order_by(Template.id.desc())
    template_type = request.args.get("template_type")
    keyword = request.args.get("keyword")
    if template_type:
        query = query.filter_by(template_type=template_type)
    if keyword:
        query = query.filter(Template.template_name.like(f"%{keyword}%"))
    return paginate(query)


@bp.post("/templates")
def create_template():
    data = request.get_json(silent=True) or {}
    template = Template(
        template_name=data.get("template_name"),
        template_type=data.get("template_type"),
        description=data.get("description"),
        duty_config=json_dumps(normalize_duty_config(data.get("duty_config") or {})) if data.get("template_type") == "duty" else None,
        work_config=json_dumps(normalize_work_config(data.get("work_config") or {})) if data.get("template_type") == "work" else None,
        status=data.get("status", "enabled"),
        created_by=data.get("created_by"),
    )
    db.session.add(template)
    db.session.flush()
    if template.template_type == "duty":
        sync_duty_template_items(template, duty_config_for(template))
    if template.template_type == "work":
        clear_work_template_items(template)
    write_operation("create_template", f"新增模板：{template.template_name}")
    db.session.commit()
    return ok(template.to_dict(), "创建成功")


@bp.post("/templates/import")
def import_templates():
    file = request.files.get("file")
    if not file:
        return fail("请上传 Excel 文件")

    sheets = read_workbook_sheets(file)
    template_rows = sheets.get("模板", [])
    item_rows = sheets.get("任务项", [])
    check_rows = sheets.get("检查项", [])
    imported_templates = 0
    template_map = {}

    for row in template_rows:
        name = pick(row, "模板名称", "template_name")
        template_type = pick(row, "模板类型", "template_type")
        if not name or not template_type:
            continue
        template = Template(
            template_name=str(name),
            template_type=str(template_type),
            description=pick(row, "说明", "description"),
            status=pick(row, "状态", "status", default="enabled"),
        )
        db.session.add(template)
        db.session.flush()
        imported_templates += 1
        template_map[str(name)] = template.id
        original_id = pick(row, "模板ID", "id")
        if original_id:
            template_map[str(original_id)] = template.id

    imported_items = 0
    for row in item_rows:
        template_key = pick(row, "模板ID", "template_id", "模板名称", "template_name")
        template_id = template_map.get(str(template_key)) or template_key
        if not template_id:
            continue
        item_name = pick(row, "事项名称", "岗位/事项名称", "item_name")
        if not item_name:
            continue
        db.session.add(TemplateItem(
            template_id=template_id,
            item_name=str(item_name),
            date=parse_date(pick(row, "日期", "date")),
            weekday=parse_int(pick(row, "星期", "weekday")),
            time_slot=pick(row, "时间段", "time_slot"),
            start_section=parse_int(pick(row, "开始节次", "start_section")),
            end_section=parse_int(pick(row, "结束节次", "end_section")),
            location_name=pick(row, "地点", "location_name"),
            need_people=parse_int(pick(row, "需要人数", "need_people"), 1),
            required_task_type=pick(row, "任务类型", "required_task_type"),
            category_id=parse_int(pick(row, "人员类别ID", "category_id")),
            group_id=parse_int(pick(row, "小组ID", "group_id")),
            remark=pick(row, "备注", "remark"),
            sort_order=parse_int(pick(row, "排序", "sort_order"), 0),
        ))
        imported_items += 1

    imported_check_items = 0
    for row in check_rows:
        template_key = pick(row, "模板ID", "template_id", "模板名称", "template_name")
        template_id = template_map.get(str(template_key)) or template_key
        if not template_id:
            continue
        item_name = pick(row, "检查项名称", "item_name")
        if not item_name:
            continue
        db.session.add(TemplateCheckItem(
            template_id=template_id,
            item_name=str(item_name),
            item_type=pick(row, "填写类型", "item_type", default="normal_abnormal"),
            options=pick(row, "选项内容", "options"),
            required=parse_bool(pick(row, "是否必填", "required"), False),
            default_value=pick(row, "默认值", "default_value"),
            sort_order=parse_int(pick(row, "排序", "sort_order"), 0),
            remark=pick(row, "备注", "remark"),
        ))
        imported_check_items += 1

    write_operation("import_templates", f"导入模板 {imported_templates} 个，任务项 {imported_items} 条，检查项 {imported_check_items} 条")
    db.session.commit()
    return ok({
        "imported": imported_templates,
        "template_items": imported_items,
        "check_items": imported_check_items,
    }, "导入成功")


@bp.get("/templates/export")
def export_templates():
    wb = Workbook()
    ws = wb.active
    ws.title = "模板"
    ws.append(["模板ID", "模板名称", "模板类型", "说明", "状态", "创建时间"])
    for template in Template.query.order_by(Template.id.asc()).all():
        ws.append([
            template.id,
            template.template_name,
            template.template_type,
            template.description,
            template.status,
            template.created_at.isoformat() if template.created_at else "",
        ])

    item_ws = wb.create_sheet("任务项")
    item_ws.append(["模板ID", "模板名称", "事项名称", "日期", "星期", "时间段", "开始节次", "结束节次", "地点", "需要人数", "任务类型", "人员类别ID", "小组ID", "备注", "排序"])
    items = TemplateItem.query.order_by(TemplateItem.template_id, TemplateItem.sort_order, TemplateItem.id).all()
    templates = {item.id: item for item in Template.query.all()}
    for item in items:
        template = templates.get(item.template_id)
        item_ws.append([
            item.template_id,
            template.template_name if template else "",
            item.item_name,
            item.date.isoformat() if item.date else "",
            item.weekday,
            item.time_slot,
            item.start_section,
            item.end_section,
            item.location_name,
            item.need_people,
            item.required_task_type,
            item.category_id,
            item.group_id,
            item.remark,
            item.sort_order,
        ])

    check_ws = wb.create_sheet("检查项")
    check_ws.append(["模板ID", "模板名称", "检查项名称", "填写类型", "选项内容", "是否必填", "默认值", "备注", "排序"])
    check_items = TemplateCheckItem.query.order_by(TemplateCheckItem.template_id, TemplateCheckItem.sort_order, TemplateCheckItem.id).all()
    for item in check_items:
        template = templates.get(item.template_id)
        check_ws.append([
            item.template_id,
            template.template_name if template else "",
            item.item_name,
            item.item_type,
            item.options,
            item.required,
            item.default_value,
            item.remark,
            item.sort_order,
        ])

    style_workbook(wb)
    path = exports_dir() / timestamp_name("templates", "xlsx")
    wb.save(path)
    write_operation("export_templates", "导出模板")
    db.session.commit()
    return send_export_file(path, "templates.xlsx")


@bp.put("/templates/<int:template_id>")
def update_template(template_id):
    template = Template.query.get_or_404(template_id)
    data = request.get_json(silent=True) or {}
    for field in ["template_name", "template_type", "description", "status"]:
        if field in data:
            setattr(template, field, data[field])
    if template.template_type == "duty" and "duty_config" in data:
        config = normalize_duty_config(data.get("duty_config") or {})
        template.duty_config = json_dumps(config)
        sync_duty_template_items(template, config)
    if template.template_type == "work" and "work_config" in data:
        config = normalize_work_config(data.get("work_config") or {})
        template.work_config = json_dumps(config)
        clear_work_template_items(template)
    write_sync("template", "template", "schedule", "update")
    write_operation("update_template", f"修改模板：{template.template_name}")
    db.session.commit()
    return ok(template.to_dict(), "更新成功")


@bp.delete("/templates/<int:template_id>")
def delete_template(template_id):
    try:
        template = Template.query.get_or_404(template_id)
        template_name = template.template_name
        check_item_ids = [
            row[0] for row in db.session.query(TemplateCheckItem.id)
            .filter_by(template_id=template_id)
            .all()
        ]
        inspection_task_ids = [
            row[0] for row in db.session.query(InspectionTask.id)
            .filter_by(template_id=template_id)
            .all()
        ]

        if inspection_task_ids:
            AbnormalRecord.query.filter(AbnormalRecord.inspection_task_id.in_(inspection_task_ids)).update(
                {"inspection_task_id": None},
                synchronize_session=False,
            )
            InspectionResult.query.filter(InspectionResult.inspection_task_id.in_(inspection_task_ids)).delete(
                synchronize_session=False
            )
            InspectionAssignment.query.filter(InspectionAssignment.inspection_task_id.in_(inspection_task_ids)).delete(
                synchronize_session=False
            )
            InspectionTask.query.filter(InspectionTask.id.in_(inspection_task_ids)).delete(synchronize_session=False)

        if check_item_ids:
            InspectionResult.query.filter(InspectionResult.check_item_id.in_(check_item_ids)).delete(
                synchronize_session=False
            )

        ScheduleTask.query.filter_by(template_id=template_id).update({"template_id": None}, synchronize_session=False)
        AiScheduleLog.query.filter_by(template_id=template_id).update({"template_id": None}, synchronize_session=False)
        TemplateItem.query.filter_by(template_id=template_id).delete(synchronize_session=False)
        TemplateCheckItem.query.filter_by(template_id=template_id).delete(synchronize_session=False)
        db.session.delete(template)
        write_operation("delete_template", f"删除模板：{template_name}")
        db.session.commit()
        return ok(message="删除成功")
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("delete template failed")
        return fail(f"删除模板失败：{exc}", 500)


@bp.post("/templates/<int:template_id>/copy")
def copy_template(template_id):
    source = Template.query.get_or_404(template_id)
    copied = Template(
        template_name=f"{source.template_name}-副本",
        template_type=source.template_type,
        description=source.description,
        duty_config=source.duty_config,
        work_config=source.work_config,
        status="enabled",
        created_by=source.created_by,
    )
    db.session.add(copied)
    db.session.flush()

    for item in TemplateItem.query.filter_by(template_id=source.id).all():
        db.session.add(TemplateItem(
            template_id=copied.id,
            item_name=item.item_name,
            date=item.date,
            weekday=item.weekday,
            time_slot=item.time_slot,
            start_section=item.start_section,
            end_section=item.end_section,
            location_name=item.location_name,
            need_people=item.need_people,
            required_task_type=item.required_task_type,
            category_id=item.category_id,
            group_id=item.group_id,
            remark=item.remark,
            sort_order=item.sort_order,
        ))

    for check_item in TemplateCheckItem.query.filter_by(template_id=source.id).all():
        db.session.add(TemplateCheckItem(
            template_id=copied.id,
            item_name=check_item.item_name,
            item_type=check_item.item_type,
            options=check_item.options,
            required=check_item.required,
            default_value=check_item.default_value,
            sort_order=check_item.sort_order,
            remark=check_item.remark,
        ))

    write_operation("copy_template", f"复制模板：{source.template_name}")
    db.session.commit()
    return ok(copied.to_dict(), "复制成功")


@bp.get("/templates/<int:template_id>/duty-config")
def get_duty_config(template_id):
    template = Template.query.get_or_404(template_id)
    if template.template_type != "duty":
        return fail("只有值班模板支持表格配置")
    config = duty_config_for(template)
    return ok(config)


@bp.put("/templates/<int:template_id>/duty-config")
def update_duty_config(template_id):
    template = Template.query.get_or_404(template_id)
    if template.template_type != "duty":
        return fail("只有值班模板支持表格配置")
    data = request.get_json(silent=True) or {}
    config = normalize_duty_config(data)
    template.duty_config = json_dumps(config)
    sync_duty_template_items(template, config)
    write_sync("template", "template", "schedule", "update")
    write_operation("update_duty_config", f"修改值班模板表格：{template.template_name}")
    db.session.commit()
    return ok(config, "保存成功")


@bp.get("/templates/<int:template_id>/work-config")
def get_work_config(template_id):
    template = Template.query.get_or_404(template_id)
    if template.template_type != "work":
        return fail("只有工作模板支持工作表配置")
    config = work_config_for(template)
    return ok(config)


@bp.put("/templates/<int:template_id>/work-config")
def update_work_config(template_id):
    template = Template.query.get_or_404(template_id)
    if template.template_type != "work":
        return fail("只有工作模板支持工作表配置")
    data = request.get_json(silent=True) or {}
    config = normalize_work_config(data)
    template.work_config = json_dumps(config)
    clear_work_template_items(template)
    write_sync("template", "template", "schedule", "update")
    write_operation("update_work_config", f"修改工作模板表格：{template.template_name}")
    db.session.commit()
    return ok(config, "保存成功")


@bp.get("/templates/<int:template_id>/preview")
def preview_template(template_id):
    template = Template.query.get_or_404(template_id)
    items = TemplateItem.query.filter_by(template_id=template_id).order_by(TemplateItem.sort_order).all()
    check_items = TemplateCheckItem.query.filter_by(template_id=template_id).order_by(TemplateCheckItem.sort_order).all()
    return ok({
        "template": template.to_dict(),
        "items": [item.to_dict() for item in items],
        "check_items": [item.to_dict() for item in check_items],
        "duty_config": duty_config_for(template) if template.template_type == "duty" else None,
        "work_config": work_config_for(template) if template.template_type == "work" else None,
    })


@bp.get("/templates/<int:template_id>/items")
def list_template_items(template_id):
    items = TemplateItem.query.filter_by(template_id=template_id).order_by(TemplateItem.sort_order, TemplateItem.id).all()
    return ok([item.to_dict() for item in items])


@bp.post("/templates/<int:template_id>/items")
def create_template_item(template_id):
    data = request.get_json(silent=True) or {}
    item = TemplateItem(
        template_id=template_id,
        item_name=data.get("item_name"),
        date=parse_date(data.get("date")),
        weekday=data.get("weekday"),
        time_slot=data.get("time_slot"),
        start_section=data.get("start_section"),
        end_section=data.get("end_section"),
        location_name=data.get("location_name"),
        need_people=data.get("need_people", 1),
        required_task_type=data.get("required_task_type"),
        category_id=data.get("category_id"),
        group_id=data.get("group_id"),
        remark=data.get("remark"),
        sort_order=data.get("sort_order", 0),
    )
    db.session.add(item)
    write_operation("create_template_item", f"新增模板任务项：{item.item_name}")
    db.session.commit()
    return ok(item.to_dict(), "创建成功")


@bp.put("/template-items/<int:item_id>")
def update_template_item(item_id):
    item = TemplateItem.query.get_or_404(item_id)
    data = request.get_json(silent=True) or {}
    for field in [
        "item_name",
        "date",
        "weekday",
        "time_slot",
        "start_section",
        "end_section",
        "location_name",
        "need_people",
        "required_task_type",
        "category_id",
        "group_id",
        "remark",
        "sort_order",
    ]:
        if field in data:
            setattr(item, field, parse_date(data[field]) if field == "date" else data[field])
    write_operation("update_template_item", f"修改模板任务项：{item.item_name}")
    db.session.commit()
    return ok(item.to_dict(), "更新成功")


@bp.delete("/template-items/<int:item_id>")
def delete_template_item(item_id):
    item = TemplateItem.query.get_or_404(item_id)
    db.session.delete(item)
    write_operation("delete_template_item", f"删除模板任务项：{item.item_name}")
    db.session.commit()
    return ok(message="删除成功")


@bp.get("/templates/<int:template_id>/check-items")
def list_check_items(template_id):
    items = TemplateCheckItem.query.filter_by(template_id=template_id).order_by(TemplateCheckItem.sort_order).all()
    return ok([item.to_dict() for item in items])


@bp.post("/templates/<int:template_id>/check-items")
def create_check_item(template_id):
    data = request.get_json(silent=True) or {}
    item = TemplateCheckItem(
        template_id=template_id,
        item_name=data.get("item_name"),
        item_type=data.get("item_type"),
        options=data.get("options"),
        required=data.get("required", False),
        default_value=data.get("default_value"),
        sort_order=data.get("sort_order", 0),
        remark=data.get("remark"),
    )
    db.session.add(item)
    write_operation("create_check_item", f"新增检查项：{item.item_name}")
    db.session.commit()
    return ok(item.to_dict(), "创建成功")


@bp.put("/check-items/<int:item_id>")
def update_check_item(item_id):
    item = TemplateCheckItem.query.get_or_404(item_id)
    data = request.get_json(silent=True) or {}
    for field in ["item_name", "item_type", "options", "required", "default_value", "sort_order", "remark"]:
        if field in data:
            setattr(item, field, data[field])
    write_operation("update_check_item", f"修改检查项：{item.item_name}")
    db.session.commit()
    return ok(item.to_dict(), "更新成功")


@bp.delete("/check-items/<int:item_id>")
def delete_check_item(item_id):
    item = TemplateCheckItem.query.get_or_404(item_id)
    db.session.delete(item)
    write_operation("delete_check_item", f"删除检查项：{item.item_name}")
    db.session.commit()
    return ok(message="删除成功")
