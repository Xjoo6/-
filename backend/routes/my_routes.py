from datetime import datetime
from pathlib import Path

from flask import Blueprint, current_app, g, request
from werkzeug.utils import secure_filename

from extensions import db
from models import (
    ClassSchedule,
    ClassScheduleLeaveRequest,
    ClassScheduleSubmitTask,
    InspectionAssignment,
    InspectionResult,
    InspectionTask,
    ScheduleResult,
    ScheduleTask,
    Template,
    TemplateCheckItem,
    User,
)
from services.duty_table_service import build_duty_table
from utils.model import json_loads
from utils.response import fail, ok


bp = Blueprint("my", __name__, url_prefix="/api/my")


def current_user():
    return getattr(g, "current_user", None)


def current_person_id():
    user = current_user()
    if not user or not user.person_id:
        return None
    return user.person_id


def to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def apply_class_schedule_payload(schedule, data, person_id):
    schedule.person_id = person_id
    for field in ["semester", "start_time", "end_time", "course_name", "classroom", "teacher"]:
        if field in data:
            setattr(schedule, field, data.get(field))
    for field in ["week_no", "weekday", "start_section", "end_section"]:
        if field in data:
            setattr(schedule, field, to_int(data.get(field)))
    schedule.source_type = data.get("source_type") or schedule.source_type or "manual"
    schedule.leave_status = schedule.leave_status or "normal"
    return schedule


def validate_class_schedule(schedule):
    if not schedule.semester:
        return "请填写学期"
    if not schedule.week_no:
        return "请选择周次"
    if not schedule.weekday or schedule.weekday < 1 or schedule.weekday > 7:
        return "星期必须在 1 到 7 之间"
    if not schedule.start_section or not schedule.end_section:
        return "请填写开始和结束节次"
    if schedule.end_section < schedule.start_section:
        return "结束节次不能早于开始节次"
    return None


def active_class_schedule_submit_task_for_person(person_id):
    task = ClassScheduleSubmitTask.query.filter_by(status="published").order_by(
        ClassScheduleSubmitTask.id.desc()
    ).first()
    if not task:
        return None
    target_person_ids = json_loads(task.person_ids, [])
    if target_person_ids and int(person_id) not in [int(item) for item in target_person_ids]:
        return None
    return task


def validate_class_schedule_submit_task(schedule, person_id):
    task = active_class_schedule_submit_task_for_person(person_id)
    if not task:
        return "管理员还没有向你发布课表提交任务"
    if str(schedule.semester or "") != str(task.semester or ""):
        return f"当前只能提交 {task.semester} 学期的课表"
    allowed_weeks = task.to_dict().get("allowed_weeks", [])
    if int(schedule.week_no or 0) not in [int(item) for item in allowed_weeks]:
        return f"当前任务只允许提交第 {', '.join(map(str, allowed_weeks))} 周课表"
    return None


@bp.get("/profile")
def my_profile():
    user = current_user()
    if not user:
        return fail("未登录", 401)
    data = user.to_dict()
    data["person"] = user.person.to_dict() if getattr(user, "person", None) else None
    return ok(data)


@bp.get("/schedules")
def my_schedules():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    results = ScheduleResult.query.filter_by(person_id=person_id).order_by(
        ScheduleResult.date.desc(),
        ScheduleResult.weekday,
        ScheduleResult.start_section,
    ).all()
    rows = []
    for result in results:
        data = result.to_dict()
        task = ScheduleTask.query.get(result.task_id)
        data["task_name"] = task.task_name if task else ""
        data["task_type"] = task.task_type if task else ""
        data["schedule_mode"] = task.schedule_mode if task else ""
        rows.append(data)
    return ok(rows)


@bp.get("/schedule-tables")
def my_schedule_tables():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)

    assigned = ScheduleResult.query.filter_by(person_id=person_id).order_by(
        ScheduleResult.date.desc(),
        ScheduleResult.weekday,
        ScheduleResult.start_section,
    ).all()
    seen = set()
    task_ids = []
    for result in assigned:
        if result.task_id in seen:
            continue
        seen.add(result.task_id)
        task_ids.append(result.task_id)

    tables = []
    for task_id in task_ids:
        task = ScheduleTask.query.get(task_id)
        if not task:
            continue
        all_results = ScheduleResult.query.filter_by(task_id=task.id).order_by(
            ScheduleResult.weekday,
            ScheduleResult.start_section,
            ScheduleResult.time_slot,
            ScheduleResult.id,
        ).all()
        item = {
            "task": task.to_dict(),
            "task_type": task.task_type,
            "results": [result.to_dict() for result in all_results],
        }
        if task.task_type == "duty":
            item["duty_table"] = build_duty_table(task.id)
        elif task.task_type == "work":
            template = Template.query.get(task.template_id) if task.template_id else None
            config = json_loads(template.work_config if template else None, {})
            item["work_config"] = config if isinstance(config, dict) else {}
        tables.append(item)
    return ok(tables)


@bp.post("/schedules/<int:result_id>/submit-member-input")
def submit_schedule_member_input(result_id):
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    result = ScheduleResult.query.get_or_404(result_id)
    if result.person_id != person_id:
        return fail("不能提交其他人的任务", 403)
    if not result.member_input_required:
        return fail("该任务不需要成员填写内容", 400)

    content = request.form.get("content", "")
    file = request.files.get("file")
    if file and file.filename:
        upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "schedule-results"
        upload_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_{secure_filename(file.filename)}"
        path = upload_dir / filename
        file.save(path)
        result.member_input_file_url = f"/uploads/schedule-results/{filename}"
    result.member_input_content = content
    result.member_input_submitted_at = datetime.utcnow()
    db.session.commit()
    return ok(result.to_dict(), "提交成功")


@bp.get("/class-schedules")
def my_class_schedules():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    schedules = ClassSchedule.query.filter_by(person_id=person_id).order_by(
        ClassSchedule.weekday,
        ClassSchedule.start_section,
    ).all()
    return ok([item.to_dict() for item in schedules])


@bp.post("/class-schedules")
def create_my_class_schedule():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    data = request.get_json(silent=True) or {}
    schedule = apply_class_schedule_payload(ClassSchedule(), data, person_id)
    message = validate_class_schedule(schedule)
    if message:
        return fail(message, 400)
    message = validate_class_schedule_submit_task(schedule, person_id)
    if message:
        return fail(message, 400)
    db.session.add(schedule)
    db.session.commit()
    return ok(schedule.to_dict(), "保存成功")


@bp.put("/class-schedules/<int:schedule_id>")
def update_my_class_schedule(schedule_id):
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    schedule = ClassSchedule.query.get_or_404(schedule_id)
    if schedule.person_id != person_id:
        return fail("不能修改其他人的课表", 403)
    data = request.get_json(silent=True) or {}
    apply_class_schedule_payload(schedule, data, person_id)
    message = validate_class_schedule(schedule)
    if message:
        return fail(message, 400)
    message = validate_class_schedule_submit_task(schedule, person_id)
    if message:
        return fail(message, 400)
    db.session.commit()
    return ok(schedule.to_dict(), "保存成功")


@bp.delete("/class-schedules/<int:schedule_id>")
def delete_my_class_schedule(schedule_id):
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    schedule = ClassSchedule.query.get_or_404(schedule_id)
    if schedule.person_id != person_id:
        return fail("不能删除其他人的课表", 403)
    ClassScheduleLeaveRequest.query.filter_by(class_schedule_id=schedule.id).delete()
    db.session.delete(schedule)
    db.session.commit()
    return ok(message="删除成功")


@bp.get("/class-schedule-submit-task")
def my_class_schedule_submit_task():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    task = active_class_schedule_submit_task_for_person(person_id)
    return ok(task.to_dict() if task else None)


@bp.post("/class-schedules/<int:schedule_id>/leave-request")
def request_my_class_schedule_leave(schedule_id):
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    schedule = ClassSchedule.query.get_or_404(schedule_id)
    if schedule.person_id != person_id:
        return fail("不能申请其他人的课表请假", 403)
    if schedule.leave_status == "approved":
        return fail("该课表已请假成功", 400)
    existing = ClassScheduleLeaveRequest.query.filter_by(
        class_schedule_id=schedule.id,
        person_id=person_id,
        status="pending",
    ).first()
    if existing:
        return ok(existing.to_dict(), "请假申请已提交，请等待管理员审批")
    data = request.get_json(silent=True) or {}
    reason = str(data.get("reason") or "").strip()
    if not reason:
        return fail("请填写请假原因", 400)
    leave_request = ClassScheduleLeaveRequest(
        class_schedule_id=schedule.id,
        person_id=person_id,
        reason=reason,
        status="pending",
    )
    schedule.leave_status = "pending"
    db.session.add(leave_request)
    db.session.commit()
    return ok(leave_request.to_dict(), "请假申请已提交，请等待管理员审批")


@bp.post("/class-schedules/batch-delete")
def delete_my_class_schedules():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    data = request.get_json(silent=True) or {}
    ids = [int(item) for item in data.get("ids", []) if item]
    if not ids:
        return fail("请选择要删除的课表", 400)
    schedules = ClassSchedule.query.filter(
        ClassSchedule.person_id == person_id,
        ClassSchedule.id.in_(ids),
    ).all()
    schedule_ids = [item.id for item in schedules]
    if schedule_ids:
        ClassScheduleLeaveRequest.query.filter(ClassScheduleLeaveRequest.class_schedule_id.in_(schedule_ids)).delete(
            synchronize_session=False
        )
    deleted = len(schedules)
    for schedule in schedules:
        db.session.delete(schedule)
    db.session.commit()
    return ok({"deleted": deleted}, "删除成功")


@bp.get("/inspections")
def my_inspections():
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    assignments = InspectionAssignment.query.filter_by(person_id=person_id).order_by(
        InspectionAssignment.id.desc()
    ).all()
    rows = []
    for assignment in assignments:
        data = assignment.to_dict()
        task = InspectionTask.query.get(assignment.inspection_task_id)
        data["task_name"] = task.task_name if task else ""
        data["template_id"] = task.template_id if task else None
        data["task_status"] = task.status if task else ""
        data["task_created_at"] = task.created_at if task else None
        rows.append(data)
    return ok(rows)


@bp.get("/inspections/<int:assignment_id>/form")
def my_inspection_form(assignment_id):
    person_id = current_person_id()
    if not person_id:
        return fail("当前账号未绑定人员", 400)
    assignment = InspectionAssignment.query.get_or_404(assignment_id)
    if assignment.person_id != person_id:
        return fail("不能查看其他人的巡检任务", 403)
    task = InspectionTask.query.get_or_404(assignment.inspection_task_id)
    check_items = TemplateCheckItem.query.filter_by(template_id=task.template_id).order_by(
        TemplateCheckItem.sort_order,
        TemplateCheckItem.id,
    ).all()
    results = InspectionResult.query.filter_by(
        inspection_task_id=task.id,
        location_id=assignment.location_id,
        person_id=person_id,
    ).all()
    return ok({
        "assignment": assignment.to_dict(),
        "task": task.to_dict(),
        "check_items": [item.to_dict() for item in check_items],
        "results": [item.to_dict() for item in results],
    })
