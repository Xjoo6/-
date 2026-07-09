from datetime import date, datetime, timedelta

from flask import Blueprint, request

from extensions import db
from models import ClassSchedule, ScheduleGenerationConfig, ScheduleResult, ScheduleTask, SemesterWeek
from services.export_service import send_export_file, write_multi_sheet_workbook
from services.log_service import write_operation
from utils.model import json_loads
from utils.response import fail, ok, page_result


bp = Blueprint("weeks", __name__, url_prefix="/api")


def parse_date(value):
    if not value:
        return None
    if hasattr(value, "year"):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


def schedule_scope_maps():
    task_ids_by_semester = {}
    task_ids_by_week = {}
    tasks = {task.id: task for task in ScheduleTask.query.all()}
    for config in ScheduleGenerationConfig.query.all():
        payload = json_loads(config.payload, {})
        semester = str(payload.get("semester") or "")
        week_no = payload.get("week_no")
        if not semester or not week_no or config.task_id not in tasks:
            continue
        week_no = int(week_no)
        task_ids_by_semester.setdefault(semester, set()).add(config.task_id)
        task_ids_by_week.setdefault((semester, week_no), set()).add(config.task_id)
    return tasks, task_ids_by_semester, task_ids_by_week


def task_summary(task_ids, tasks):
    selected = [tasks[task_id] for task_id in task_ids if task_id in tasks]
    result_rows = ScheduleResult.query.filter(ScheduleResult.task_id.in_(task_ids)).all() if task_ids else []
    return {
        "schedule_task_count": len(selected),
        "published_task_count": len([task for task in selected if task.status == "published"]),
        "result_count": len(result_rows),
        "vacant_count": len([item for item in result_rows if item.conflict_status == "vacant"]),
        "conflict_count": len([item for item in result_rows if item.conflict_status == "conflict"]),
    }


def class_schedule_count(semester, week_no=None):
    query = ClassSchedule.query.filter_by(semester=semester)
    if week_no:
        query = query.filter_by(week_no=week_no)
    return query.count()


def period_rows(keyword="", status=""):
    query = SemesterWeek.query
    if status:
        query = query.filter(SemesterWeek.status == status)
    if keyword:
        query = query.filter(SemesterWeek.semester.like(f"%{keyword}%"))
    weeks = query.order_by(SemesterWeek.semester.desc(), SemesterWeek.week_no.asc()).all()
    grouped = {}
    for week in weeks:
        grouped.setdefault(week.semester, []).append(week)

    tasks, task_ids_by_semester, _ = schedule_scope_maps()
    rows = []
    today = date.today()
    for semester, semester_weeks in grouped.items():
        start_dates = [week.start_date for week in semester_weeks if week.start_date]
        end_dates = [week.end_date for week in semester_weeks if week.end_date]
        current_week = next(
            (week for week in semester_weeks if week.start_date and week.end_date and week.start_date <= today <= week.end_date),
            None,
        ) or next((week for week in semester_weeks if week.is_current), None)
        task_ids = task_ids_by_semester.get(semester, set())
        summary = task_summary(task_ids, tasks)
        rows.append({
            "semester": semester,
            "week_count": len(semester_weeks),
            "enabled_week_count": len([week for week in semester_weeks if week.status == "enabled"]),
            "start_date": min(start_dates).isoformat() if start_dates else "",
            "end_date": max(end_dates).isoformat() if end_dates else "",
            "is_current": bool(current_week),
            "current_week_no": current_week.week_no if current_week else None,
            "class_schedule_count": class_schedule_count(semester),
            **summary,
        })
    rows.sort(key=lambda item: item["semester"], reverse=True)
    return rows


@bp.get("/semester-periods")
def list_semester_periods():
    keyword = request.args.get("keyword") or ""
    status = request.args.get("status") or ""
    return ok(period_rows(keyword, status))


@bp.get("/semester-periods/summary")
def semester_period_summary():
    semester = request.args.get("semester")
    if not semester:
        return fail("学期不能为空")
    return ok(semester_summary_data(semester))


def semester_summary_data(semester):
    weeks = SemesterWeek.query.filter_by(semester=semester).order_by(SemesterWeek.week_no.asc()).all()
    tasks, task_ids_by_semester, task_ids_by_week = schedule_scope_maps()
    week_rows = []
    for week in weeks:
        task_ids = task_ids_by_week.get((semester, int(week.week_no)), set())
        week_rows.append({
            **week.to_dict(),
            "class_schedule_count": class_schedule_count(semester, week.week_no),
            **task_summary(task_ids, tasks),
        })

    task_ids = task_ids_by_semester.get(semester, set())
    task_rows = []
    for task_id in sorted(task_ids, reverse=True):
        task = tasks.get(task_id)
        if not task:
            continue
        config = ScheduleGenerationConfig.query.filter_by(task_id=task_id).first()
        payload = json_loads(config.payload, {}) if config else {}
        task_rows.append({
            **task.to_dict(),
            "semester": payload.get("semester"),
            "week_no": payload.get("week_no"),
            "week_id": payload.get("week_id"),
        })

    period = next((row for row in period_rows(semester) if row["semester"] == semester), {
        "semester": semester,
        "week_count": len(weeks),
        "class_schedule_count": class_schedule_count(semester),
        **task_summary(task_ids, tasks),
    })
    return {
        "period": period,
        "weeks": week_rows,
        "tasks": task_rows,
    }


@bp.delete("/semester-periods")
def delete_semester_period():
    semester = request.args.get("semester")
    if not semester:
        return fail("学期不能为空")
    count = SemesterWeek.query.filter_by(semester=semester).delete()
    write_operation("delete_semester_period", f"删除学期周次：{semester}，共 {count} 周")
    db.session.commit()
    return ok({"deleted": count}, "删除成功")


@bp.get("/semester-periods/export")
def export_semester_period():
    semester = request.args.get("semester")
    if not semester:
        return fail("学期不能为空")
    data = semester_summary_data(semester)
    period = data.get("period") or {}
    weeks = data.get("weeks") or []
    tasks = data.get("tasks") or []

    sheets = [
        {
            "title": "学期概览",
            "headers": ["学年学期", "周次数", "启用周次", "日期范围", "当前周", "排班任务", "已发布", "课表记录", "冲突数", "空缺数"],
            "rows": [[
                period.get("semester") or semester,
                period.get("week_count") or 0,
                period.get("enabled_week_count") or 0,
                f"{period.get('start_date') or ''} ~ {period.get('end_date') or ''}",
                period.get("current_week_no") or "",
                period.get("schedule_task_count") or 0,
                period.get("published_task_count") or 0,
                period.get("class_schedule_count") or 0,
                period.get("conflict_count") or 0,
                period.get("vacant_count") or 0,
            ]],
        },
        {
            "title": "周次明细",
            "headers": ["周次", "开始日期", "结束日期", "当前周", "状态", "课表记录", "排班任务", "已发布", "冲突数", "空缺数", "备注"],
            "rows": [[
                item.get("week_no"),
                item.get("start_date"),
                item.get("end_date"),
                "是" if item.get("is_current") else "否",
                item.get("status"),
                item.get("class_schedule_count") or 0,
                item.get("schedule_task_count") or 0,
                item.get("published_task_count") or 0,
                item.get("conflict_count") or 0,
                item.get("vacant_count") or 0,
                item.get("remark") or "",
            ] for item in weeks],
        },
        {
            "title": "排班任务",
            "headers": ["任务名称", "周次", "任务类型", "排班方式", "状态", "开始日期", "结束日期", "创建时间"],
            "rows": [[
                item.get("task_name"),
                item.get("week_no") or "",
                item.get("task_type"),
                item.get("schedule_mode"),
                item.get("status"),
                item.get("start_date"),
                item.get("end_date"),
                item.get("created_at"),
            ] for item in tasks],
        },
    ]
    path = write_multi_sheet_workbook(sheets, "semester_period_summary")
    write_operation("export_semester_period", f"导出学期汇总表：{semester}")
    return send_export_file(path, f"{semester}_summary.xlsx")


@bp.get("/semester-weeks")
def list_semester_weeks():
    query = SemesterWeek.query.order_by(SemesterWeek.semester.desc(), SemesterWeek.week_no.asc())
    semester = request.args.get("semester")
    status = request.args.get("status")
    keyword = request.args.get("keyword")
    if semester:
        query = query.filter(SemesterWeek.semester == semester)
    if status:
        query = query.filter(SemesterWeek.status == status)
    if keyword:
        query = query.filter(SemesterWeek.semester.like(f"%{keyword}%"))
    return paginate(query)


@bp.post("/semester-weeks")
def create_semester_week():
    data = request.get_json(silent=True) or {}
    week = SemesterWeek(
        semester=data.get("semester"),
        week_no=data.get("week_no"),
        start_date=parse_date(data.get("start_date")),
        end_date=parse_date(data.get("end_date")),
        is_current=bool(data.get("is_current")),
        status=data.get("status", "enabled"),
        remark=data.get("remark"),
    )
    if not week.semester or not week.week_no or not week.start_date or not week.end_date:
        return fail("学期、周次、开始日期、结束日期不能为空")
    if week.is_current:
        SemesterWeek.query.update({"is_current": False})
    db.session.add(week)
    write_operation("create_semester_week", f"新增周次：{week.semester} 第{week.week_no}周")
    db.session.commit()
    return ok(week.to_dict(), "创建成功")


@bp.put("/semester-weeks/<int:week_id>")
def update_semester_week(week_id):
    week = SemesterWeek.query.get_or_404(week_id)
    data = request.get_json(silent=True) or {}
    for field in ["semester", "week_no", "status", "remark"]:
        if field in data:
            setattr(week, field, data[field])
    for field in ["start_date", "end_date"]:
        if field in data:
            setattr(week, field, parse_date(data[field]))
    if "is_current" in data:
        week.is_current = bool(data["is_current"])
        if week.is_current:
            SemesterWeek.query.filter(SemesterWeek.id != week.id).update({"is_current": False})
    write_operation("update_semester_week", f"修改周次：{week.semester} 第{week.week_no}周")
    db.session.commit()
    return ok(week.to_dict(), "更新成功")


@bp.delete("/semester-weeks/<int:week_id>")
def delete_semester_week(week_id):
    week = SemesterWeek.query.get_or_404(week_id)
    db.session.delete(week)
    write_operation("delete_semester_week", f"删除周次：{week.semester} 第{week.week_no}周")
    db.session.commit()
    return ok(message="删除成功")


@bp.post("/semester-weeks/<int:week_id>/set-current")
def set_current_week(week_id):
    week = SemesterWeek.query.get_or_404(week_id)
    SemesterWeek.query.update({"is_current": False})
    week.is_current = True
    write_operation("set_current_week", f"设置当前周：{week.semester} 第{week.week_no}周")
    db.session.commit()
    return ok(week.to_dict(), "设置成功")


@bp.post("/semester-weeks/batch-generate")
def batch_generate_weeks():
    data = request.get_json(silent=True) or {}
    semester = data.get("semester")
    first_monday = parse_date(data.get("first_monday"))
    week_count = int(data.get("week_count") or 20)
    if not semester or not first_monday:
        return fail("学期和第一周周一日期不能为空")
    created = []
    for index in range(week_count):
        week_no = index + 1
        start_date = first_monday + timedelta(days=index * 7)
        end_date = start_date + timedelta(days=6)
        week = SemesterWeek.query.filter_by(semester=semester, week_no=week_no).first()
        if not week:
            week = SemesterWeek(
                semester=semester,
                week_no=week_no,
                start_date=start_date,
                end_date=end_date,
                status="enabled",
            )
            db.session.add(week)
            created.append(week)
    write_operation("batch_generate_semester_weeks", f"批量生成周次：{semester} {len(created)}条")
    db.session.commit()
    return ok({"created": len(created)}, "生成成功")
