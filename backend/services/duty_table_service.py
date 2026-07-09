from collections import OrderedDict

from models import ScheduleResult, ScheduleTask, Template
from utils.model import json_loads


WEEKDAY_LABELS = {
    1: "星期一",
    2: "星期二",
    3: "星期三",
    4: "星期四",
    5: "星期五",
    6: "星期六",
    7: "星期日",
}


def _configured_layout(task):
    if not task.template_id:
        return None
    template = Template.query.get(task.template_id)
    config = json_loads(template.duty_config if template else None, {})
    if not isinstance(config, dict) or not config.get("rows") or not config.get("columns"):
        return None
    return config


def _column_value(column, index):
    return str(column.get("id") or f"column-{index}")


def _row_key(row, index):
    return str(row.get("id") or f"row-{index}")


def _find_config_row(result, rows):
    for index, row in enumerate(rows):
        same_time_slot = row.get("time_slot") and row.get("time_slot") == result.time_slot
        same_section = (
            row.get("start_section") == result.start_section
            and row.get("end_section") == result.end_section
        )
        if same_time_slot or same_section:
            return _row_key(row, index)
    return result.time_slot or f"{result.start_section or ''}-{result.end_section or ''}"


def _find_config_column(result, columns):
    for index, column in enumerate(columns):
        if column.get("weekday") == result.weekday:
            return _column_value(column, index)
    return str(result.weekday or 0)


def build_duty_table(task_id):
    task = ScheduleTask.query.get_or_404(task_id)
    results = ScheduleResult.query.filter_by(task_id=task_id).order_by(
        ScheduleResult.start_section,
        ScheduleResult.end_section,
        ScheduleResult.time_slot,
        ScheduleResult.weekday,
        ScheduleResult.id,
    ).all()

    slots = OrderedDict()
    weekdays = OrderedDict()
    matrix = {}
    cells = {}
    contacts = OrderedDict()
    config = _configured_layout(task)

    if config:
        for index, row in enumerate(config.get("rows") or []):
            key = _row_key(row, index)
            slots.setdefault(key, {
                "key": key,
                "label": row.get("label") or row.get("time_slot") or key,
                "group": row.get("group") or "",
                "time_slot": row.get("time_slot"),
                "start_section": row.get("start_section"),
                "end_section": row.get("end_section"),
            })
        for index, column in enumerate(config.get("columns") or []):
            value = _column_value(column, index)
            weekdays.setdefault(value, {
                "value": value,
                "weekday": column.get("weekday"),
                "label": column.get("label") or WEEKDAY_LABELS.get(column.get("weekday"), value),
            })
        for row_id, row_cells in (config.get("cells") or {}).items():
            if not isinstance(row_cells, dict):
                continue
            for column_id, text in row_cells.items():
                if text:
                    matrix.setdefault(str(row_id), {}).setdefault(str(column_id), []).append(str(text))

    for result in results:
        slot_key = _find_config_row(result, config.get("rows") or []) if config else result.time_slot or f"{result.start_section or ''}-{result.end_section or ''}"
        slots.setdefault(slot_key, {
            "key": slot_key,
            "label": result.time_slot or slot_key,
            "start_section": result.start_section,
            "end_section": result.end_section,
        })

        weekday = _find_config_column(result, config.get("columns") or []) if config else result.weekday or 0
        weekdays.setdefault(weekday, {
            "value": weekday,
            "weekday": result.weekday or 0,
            "label": WEEKDAY_LABELS.get(result.weekday, f"星期{result.weekday}" if result.weekday else "未指定"),
        })

        person = result.person
        text = "空缺"
        if person:
            phone = result.phone or person.phone or ""
            text = f"{person.name}\n{phone}" if phone else person.name
            contacts.setdefault(person.id, {
                "id": person.id,
                "name": person.name,
                "phone": phone,
                "college": person.college,
                "class_name": person.class_name,
                "student_no": person.student_no,
            })
        elif result.conflict_reason:
            text = f"空缺\n{result.conflict_reason}"

        cell_values = matrix.setdefault(str(slot_key), {}).setdefault(str(weekday), [])
        if cell_values and len(cell_values) == 1 and cell_values[0] == (config.get("cells") or {}).get(str(slot_key), {}).get(str(weekday)):
            cell_values.clear()
        cell_values.append(text)
        cells.setdefault(str(slot_key), {}).setdefault(str(weekday), [])
        cells[str(slot_key)][str(weekday)].append({
            "id": result.id,
            "person_id": result.person_id,
            "person_name": person.name if person else "",
            "phone": result.phone or (person.phone if person else ""),
            "remark": result.remark,
            "conflict_status": result.conflict_status,
            "conflict_reason": result.conflict_reason,
        })

    compact_matrix = {
        slot: {weekday: "\n".join(values) for weekday, values in row.items()}
        for slot, row in matrix.items()
    }

    if config:
        sorted_weekdays = list(weekdays.values())
    else:
        sorted_weekdays = sorted(weekdays.values(), key=lambda item: item["value"])
    return {
        "task": task.to_dict(),
        "title": (config or {}).get("title") or task.task_name,
        "corner_header": (config or {}).get("corner_header", ""),
        "row_header": (config or {}).get("row_header") or "时间段",
        "side_header": (config or {}).get("side_header") or "联系人名单",
        "show_contacts": (config or {}).get("show_contacts", True),
        "time_slots": list(slots.values()),
        "weekdays": sorted_weekdays,
        "matrix": compact_matrix,
        "cells": cells,
        "contacts": list(contacts.values()),
    }
