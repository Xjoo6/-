from datetime import date, timedelta

from flask import Blueprint

from extensions import db
from models import (
    AbnormalRecord,
    CheckLocation,
    ClassSchedule,
    ClassScheduleLeaveRequest,
    GroupMember,
    InspectionAssignment,
    Person,
    PersonCategory,
    ScheduleResult,
    ScheduleTask,
    Template,
    WorkGroup,
)
from services.export_service import autosize, exports_dir, send_export_file, timestamp_name
from services.log_service import write_operation
from utils.response import ok


bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@bp.get("/summary")
def summary():
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    uploaded_count = db.session.query(ClassSchedule.person_id).distinct().count()
    total_person = Person.query.count()
    total_assignments = InspectionAssignment.query.count()
    submitted_assignments = InspectionAssignment.query.filter_by(status="submitted").count()
    completion_rate = round(submitted_assignments * 100 / total_assignments, 2) if total_assignments else 0

    return ok({
        "person_count": total_person,
        "category_count": PersonCategory.query.count(),
        "group_count": WorkGroup.query.count(),
        "location_count": CheckLocation.query.count(),
        "schedule_uploaded_count": uploaded_count,
        "schedule_missing_count": max(total_person - uploaded_count, 0),
        "pending_class_leave_count": ClassScheduleLeaveRequest.query.filter_by(status="pending").count(),
        "template_count": Template.query.count(),
        "week_task_count": ScheduleTask.query.filter(ScheduleTask.created_at >= week_start, ScheduleTask.created_at <= week_end).count(),
        "week_duty_count": ScheduleResult.query.filter(ScheduleResult.date >= week_start, ScheduleResult.date <= week_end).count(),
        "inspection_completion_rate": completion_rate,
        "abnormal_count": AbnormalRecord.query.count(),
    })


@bp.get("/person-task-count")
def person_task_count():
    rows = (
        db.session.query(Person.name, db.func.count(ScheduleResult.id))
        .outerjoin(ScheduleResult, ScheduleResult.person_id == Person.id)
        .group_by(Person.id)
        .all()
    )
    return ok([{"name": name, "count": count} for name, count in rows])


@bp.get("/group-task-count")
def group_task_count():
    groups = WorkGroup.query.all()
    data = []
    for group in groups:
        ids = [m.person_id for m in GroupMember.query.filter_by(group_id=group.id).all()]
        count = ScheduleResult.query.filter(ScheduleResult.person_id.in_(ids)).count() if ids else 0
        data.append({"group_name": group.group_name, "count": count})
    return ok(data)


@bp.get("/category-task-count")
def category_task_count():
    categories = PersonCategory.query.all()
    data = []
    for category in categories:
        person_ids = [person.id for person in Person.query.filter_by(category_id=category.id).all()]
        count = ScheduleResult.query.filter(ScheduleResult.person_id.in_(person_ids)).count() if person_ids else 0
        data.append({"category_name": category.category_name, "count": count})
    return ok(data)


@bp.get("/location-abnormal-count")
def location_abnormal_count():
    rows = (
        db.session.query(CheckLocation.location_name, db.func.count(AbnormalRecord.id))
        .outerjoin(AbnormalRecord, AbnormalRecord.location_id == CheckLocation.id)
        .group_by(CheckLocation.id)
        .all()
    )
    return ok([{"location_name": name, "count": count} for name, count in rows])


@bp.get("/schedule-upload-count")
def schedule_upload_count():
    uploaded = db.session.query(ClassSchedule.person_id).distinct().count()
    total = Person.query.count()
    return ok({"uploaded": uploaded, "missing": max(total - uploaded, 0)})


@bp.get("/template-use-count")
def template_use_count():
    rows = (
        db.session.query(Template.template_name, db.func.count(ScheduleTask.id))
        .outerjoin(ScheduleTask, ScheduleTask.template_id == Template.id)
        .group_by(Template.id)
        .order_by(db.func.count(ScheduleTask.id).desc())
        .all()
    )
    return ok([{"template_name": name, "count": count} for name, count in rows])


@bp.get("/export")
def export_dashboard_stats():
    summary_data = summary()["data"]

    person_rows = person_task_count()["data"]
    category_rows = category_task_count()["data"]
    group_rows = group_task_count()["data"]
    location_rows = location_abnormal_count()["data"]
    template_rows = template_use_count()["data"]

    rows = []
    rows.append(["统计项目", "数值"])
    for key, label in [
        ("person_count", "总人员数"),
        ("category_count", "人员类别数量"),
        ("group_count", "小组数量"),
        ("location_count", "检查地点数量"),
        ("schedule_uploaded_count", "已上传课表人数"),
        ("schedule_missing_count", "未上传课表人数"),
        ("pending_class_leave_count", "待审批课表请假"),
        ("template_count", "模板数量"),
        ("week_task_count", "本周任务数量"),
        ("week_duty_count", "本周值班次数"),
        ("inspection_completion_rate", "巡检完成率"),
        ("abnormal_count", "异常数量"),
    ]:
        rows.append([label, summary_data.get(key)])

    rows.extend([[], ["个人任务次数", "次数"]])
    rows.extend([[item["name"], item["count"]] for item in person_rows])
    rows.extend([[], ["人员类别任务次数", "次数"]])
    rows.extend([[item["category_name"], item["count"]] for item in category_rows])
    rows.extend([[], ["小组任务次数", "次数"]])
    rows.extend([[item["group_name"], item["count"]] for item in group_rows])
    rows.extend([[], ["地点异常次数", "次数"]])
    rows.extend([[item["location_name"], item["count"]] for item in location_rows])
    rows.extend([[], ["模板使用次数", "次数"]])
    rows.extend([[item["template_name"], item["count"]] for item in template_rows])

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "统计数据"
    for row in rows:
        ws.append(row)
    header_fill = PatternFill("solid", fgColor="DCEBFF")
    section_titles = {"统计项目", "个人任务次数", "人员类别任务次数", "小组任务次数", "地点异常次数", "模板使用次数"}
    for row in ws.iter_rows():
        if row[0].value in section_titles:
            for cell in row:
                cell.font = Font(bold=True)
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal="center")
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(vertical="center", wrap_text=True)
    autosize(ws)
    path = exports_dir() / timestamp_name("dashboard_stats", "xlsx")
    wb.save(path)
    write_operation("export_dashboard_stats", "导出统计数据")
    db.session.commit()
    return send_export_file(path, "dashboard_stats.xlsx")
