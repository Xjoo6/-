import json
from pathlib import Path
from uuid import uuid4

from datetime import datetime, timedelta

from flask import Blueprint, current_app, g, request

from extensions import db
from models import ClassSchedule, ClassScheduleLeaveRequest, ClassScheduleSubmitTask, Person, ScheduleUploadRecord, SemesterWeek
from services.class_schedule_service import has_class_conflict
from services.ai_service import ai_configured, recognize_class_schedule_image
from services.export_service import pick, read_workbook_sheets, send_export_file, write_multi_sheet_workbook
from services.log_service import write_operation, write_sync
from utils.response import fail, ok, page_result


bp = Blueprint("class_schedules", __name__, url_prefix="/api")


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


def schedule_item_sort_key(item):
    def to_int(value, default=99):
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    return (
        to_int(item.get("weekday")),
        to_int(item.get("start_section")),
        to_int(item.get("end_section")),
    )


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_date(value):
    if not value:
        return None
    if hasattr(value, "year"):
        return value
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def active_submit_task():
    return ClassScheduleSubmitTask.query.filter_by(status="published").order_by(
        ClassScheduleSubmitTask.id.desc()
    ).first()


def normalize_int_list(values):
    result = []
    for value in values or []:
        item = to_int(value)
        if item is not None and item not in result:
            result.append(item)
    return result


def resolve_submit_task_scope(data):
    week_id = to_int(data.get("week_id"))
    if not week_id:
        week_count = int(data.get("week_count") or 30)
        allowed_weeks = normalize_int_list(data.get("allowed_weeks")) or list(range(1, week_count + 1))
        return {
            "semester": data.get("semester"),
            "week_count": week_count,
            "allowed_weeks": allowed_weeks,
            "first_monday": parse_date(data.get("first_monday")),
        }

    week = SemesterWeek.query.get(week_id)
    if not week:
        raise ValueError("选择的周次不存在")
    semester_weeks = SemesterWeek.query.filter_by(semester=week.semester).all()
    first_week = next((item for item in semester_weeks if item.week_no == 1), None)
    week_count = max([item.week_no for item in semester_weeks] or [week.week_no])
    first_monday = first_week.start_date if first_week else week.start_date - timedelta(days=(week.week_no - 1) * 7)
    return {
        "semester": week.semester,
        "week_count": week_count,
        "allowed_weeks": [week.week_no],
        "first_monday": first_monday,
    }


def validate_person_submit_permission(semester, week_no, person_id=None):
    task = active_submit_task()
    if not task:
        return False, "管理员还没有发布课表提交任务"
    if str(semester or "") != str(task.semester or ""):
        return False, f"当前只能上传 {task.semester} 学期的课表"
    target_person_ids = task.to_dict().get("person_ids", [])
    if person_id and target_person_ids and int(person_id) not in target_person_ids:
        return False, "当前课表提交任务没有指定你上传"
    week_no = to_int(week_no)
    allowed_weeks = task.to_dict().get("allowed_weeks", [])
    if week_no not in allowed_weeks:
        return False, f"当前任务只允许上传第 {', '.join(map(str, allowed_weeks))} 周课表"
    return True, ""


def source_value(value, default="excel"):
    text = str(value or "").strip()
    if text in {"图片识别", "AI识别", "image", "ai", "ocr"}:
        return "image"
    if text in {"手动", "manual"}:
        return "manual"
    if text in {"Excel", "excel"}:
        return "excel"
    return text or default


def source_label(value):
    return {
        "manual": "手动",
        "excel": "Excel",
        "image": "图片识别",
    }.get(value or "", value or "")


def upload_status_label(value):
    return {
        "pending": "待识别",
        "success": "识别成功",
        "failed": "识别失败",
        "confirmed": "已确认",
    }.get(value or "", value or "")


@bp.get("/class-schedule-leave-requests")
def list_class_schedule_leave_requests():
    query = ClassScheduleLeaveRequest.query.join(Person, ClassScheduleLeaveRequest.person_id == Person.id).order_by(
        (ClassScheduleLeaveRequest.status == "pending").desc(),
        ClassScheduleLeaveRequest.id.desc(),
    )
    status = request.args.get("status")
    keyword = (request.args.get("keyword") or "").strip()
    if status:
        query = query.filter(ClassScheduleLeaveRequest.status == status)
    if keyword:
        query = query.filter(Person.name.like(f"%{keyword}%"))
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.post("/class-schedule-leave-requests/<int:request_id>/approve")
def approve_class_schedule_leave_request(request_id):
    leave_request = ClassScheduleLeaveRequest.query.get_or_404(request_id)
    current_user = getattr(g, "current_user", None)
    data = request.get_json(silent=True) or {}
    leave_request.status = "approved"
    leave_request.review_remark = data.get("review_remark")
    leave_request.reviewed_by = current_user.id if current_user else None
    leave_request.reviewed_at = datetime.utcnow()
    if leave_request.class_schedule:
        leave_request.class_schedule.leave_status = "approved"
    ClassScheduleLeaveRequest.query.filter(
        ClassScheduleLeaveRequest.id != leave_request.id,
        ClassScheduleLeaveRequest.class_schedule_id == leave_request.class_schedule_id,
        ClassScheduleLeaveRequest.status == "pending",
    ).update({
        "status": "rejected",
        "review_remark": "同一课表已有请假通过",
        "reviewed_by": current_user.id if current_user else None,
        "reviewed_at": datetime.utcnow(),
    }, synchronize_session=False)
    write_operation("approve_class_schedule_leave", f"同意课表请假申请：{leave_request.id}", getattr(current_user, "id", None))
    db.session.commit()
    return ok(leave_request.to_dict(), "已同意请假")


@bp.post("/class-schedule-leave-requests/<int:request_id>/reject")
def reject_class_schedule_leave_request(request_id):
    leave_request = ClassScheduleLeaveRequest.query.get_or_404(request_id)
    current_user = getattr(g, "current_user", None)
    data = request.get_json(silent=True) or {}
    leave_request.status = "rejected"
    leave_request.review_remark = data.get("review_remark")
    leave_request.reviewed_by = current_user.id if current_user else None
    leave_request.reviewed_at = datetime.utcnow()
    if leave_request.class_schedule and leave_request.class_schedule.leave_status != "approved":
        leave_request.class_schedule.leave_status = "rejected"
    write_operation("reject_class_schedule_leave", f"驳回课表请假申请：{leave_request.id}", getattr(current_user, "id", None))
    db.session.commit()
    return ok(leave_request.to_dict(), "已驳回请假")


@bp.get("/class-schedule-submit-tasks")
def list_class_schedule_submit_tasks():
    query = ClassScheduleSubmitTask.query.order_by(ClassScheduleSubmitTask.id.desc())
    semester = request.args.get("semester")
    status = request.args.get("status")
    if semester:
        query = query.filter_by(semester=semester)
    if status:
        query = query.filter_by(status=status)
    return paginate(query)


@bp.post("/class-schedule-submit-tasks")
def create_class_schedule_submit_task():
    data = request.get_json(silent=True) or {}
    try:
        scope = resolve_submit_task_scope(data)
    except ValueError as exc:
        return fail(str(exc), 400)
    person_ids = normalize_int_list(data.get("person_ids"))
    current_user = getattr(g, "current_user", None)
    task = ClassScheduleSubmitTask(
        task_name=data.get("task_name") or f"{scope.get('semester')}课表提交任务",
        semester=scope.get("semester"),
        week_count=scope.get("week_count"),
        allowed_weeks=json.dumps(scope.get("allowed_weeks") or [], ensure_ascii=False),
        person_ids=json.dumps(person_ids, ensure_ascii=False),
        first_monday=scope.get("first_monday"),
        status=data.get("status", "draft"),
        remark=data.get("remark"),
        created_by=current_user.id if current_user else None,
    )
    if not task.semester:
        return fail("学期不能为空")
    if not person_ids:
        return fail("请至少指定一名需要提交课表的人员", 400)
    if task.status == "published":
        ClassScheduleSubmitTask.query.filter_by(status="published").update({"status": "closed"})
    db.session.add(task)
    write_operation("create_class_schedule_submit_task", f"发布课表提交任务：{task.task_name}")
    db.session.commit()
    return ok(task.to_dict(), "保存成功")


@bp.put("/class-schedule-submit-tasks/<int:task_id>")
def update_class_schedule_submit_task(task_id):
    task = ClassScheduleSubmitTask.query.get_or_404(task_id)
    data = request.get_json(silent=True) or {}
    for field in ["task_name", "semester", "status", "remark"]:
        if field in data:
            setattr(task, field, data[field])
    if "week_id" in data or "week_count" in data or "allowed_weeks" in data or "first_monday" in data:
        try:
            scope = resolve_submit_task_scope({
                "week_id": data.get("week_id"),
                "semester": data.get("semester", task.semester),
                "week_count": data.get("week_count", task.week_count),
                "allowed_weeks": data.get("allowed_weeks", task.to_dict().get("allowed_weeks")),
                "first_monday": data.get("first_monday", task.first_monday),
            })
        except ValueError as exc:
            return fail(str(exc), 400)
        task.semester = scope.get("semester")
        task.week_count = scope.get("week_count")
        task.allowed_weeks = json.dumps(scope.get("allowed_weeks") or [], ensure_ascii=False)
        task.first_monday = scope.get("first_monday")
    if "person_ids" in data:
        person_ids = normalize_int_list(data.get("person_ids"))
        if not person_ids:
            return fail("请至少指定一名需要提交课表的人员", 400)
        task.person_ids = json.dumps(person_ids, ensure_ascii=False)
    if task.status == "published":
        ClassScheduleSubmitTask.query.filter(
            ClassScheduleSubmitTask.id != task.id,
            ClassScheduleSubmitTask.status == "published",
        ).update({"status": "closed"}, synchronize_session=False)
    db.session.commit()
    return ok(task.to_dict(), "更新成功")


@bp.post("/class-schedule-submit-tasks/<int:task_id>/publish")
def publish_class_schedule_submit_task(task_id):
    task = ClassScheduleSubmitTask.query.get_or_404(task_id)
    ClassScheduleSubmitTask.query.filter(
        ClassScheduleSubmitTask.id != task.id,
        ClassScheduleSubmitTask.status == "published",
    ).update({"status": "closed"}, synchronize_session=False)
    task.status = "published"
    db.session.commit()
    return ok(task.to_dict(), "发布成功")


@bp.post("/class-schedule-submit-tasks/<int:task_id>/close")
def close_class_schedule_submit_task(task_id):
    task = ClassScheduleSubmitTask.query.get_or_404(task_id)
    task.status = "closed"
    db.session.commit()
    return ok(task.to_dict(), "已关闭")


@bp.delete("/class-schedule-submit-tasks/<int:task_id>")
def delete_class_schedule_submit_task(task_id):
    task = ClassScheduleSubmitTask.query.get_or_404(task_id)
    db.session.delete(task)
    db.session.commit()
    return ok(message="删除成功")


def parse_ai_items(value):
    if not value:
        return []
    if isinstance(value, list):
        return value
    try:
        parsed = json.loads(str(value))
    except (TypeError, json.JSONDecodeError):
        return []
    if isinstance(parsed, dict):
        return parsed.get("items") or []
    if isinstance(parsed, list):
        return parsed
    return []


def person_lookup():
    people = Person.query.all()
    by_id = {str(item.id): item for item in people}
    by_name = {item.name: item for item in people if item.name}
    by_phone = {item.phone: item for item in people if item.phone}
    by_student_no = {item.student_no: item for item in people if item.student_no}
    return by_id, by_name, by_phone, by_student_no


def resolve_person_id(row, lookups):
    by_id, by_name, by_phone, by_student_no = lookups
    raw_id = pick(row, "人员ID", "person_id")
    if raw_id and str(raw_id) in by_id:
        return by_id[str(raw_id)].id
    phone = pick(row, "手机号", "phone")
    if phone and str(phone) in by_phone:
        return by_phone[str(phone)].id
    student_no = pick(row, "学号", "student_no")
    if student_no and str(student_no) in by_student_no:
        return by_student_no[str(student_no)].id
    name = pick(row, "姓名", "人员", "person_name")
    if name and str(name) in by_name:
        return by_name[str(name)].id
    return None


def class_schedule_key(person_id, item):
    return (
        person_id,
        str(item.get("semester") or ""),
        to_int(item.get("week_no")),
        to_int(item.get("weekday")),
        to_int(item.get("start_section")),
        to_int(item.get("end_section")),
        str(item.get("course_name") or ""),
        str(item.get("classroom") or ""),
        str(item.get("teacher") or ""),
    )


def class_schedule_exists(key):
    person_id, semester, week_no, weekday, start_section, end_section, course_name, classroom, teacher = key
    return ClassSchedule.query.filter_by(
        person_id=person_id,
        semester=semester or None,
        week_no=week_no,
        weekday=weekday,
        start_section=start_section,
        end_section=end_section,
        course_name=course_name or None,
        classroom=classroom or None,
        teacher=teacher or None,
    ).first() is not None


def build_schedule_item(row, source_type="excel"):
    return {
        "semester": pick(row, "学年学期", "学期", "semester"),
        "week_no": to_int(pick(row, "周次", "week_no")),
        "weekday": to_int(pick(row, "星期", "weekday")),
        "start_section": to_int(pick(row, "开始节次", "start_section")),
        "end_section": to_int(pick(row, "结束节次", "end_section")),
        "start_time": pick(row, "开始时间", "start_time", default=""),
        "end_time": pick(row, "结束时间", "end_time", default=""),
        "course_name": pick(row, "课程名称", "course_name", default=""),
        "classroom": pick(row, "上课地点", "教室", "classroom", default=""),
        "teacher": pick(row, "任课教师", "教师", "teacher", default=""),
        "source_type": source_value(pick(row, "来源", "source_type"), source_type),
    }


def merge_schedule_item(base, override):
    merged = dict(base)
    for key, value in override.items():
        if value not in (None, ""):
            merged[key] = value
    return merged


def add_schedule_from_item(person_id, item, seen_keys):
    if not person_id:
        return "failed"
    if not all([item.get("weekday"), item.get("start_section"), item.get("end_section")]):
        return "failed"
    key = class_schedule_key(person_id, item)
    if key in seen_keys or class_schedule_exists(key):
        return "skipped"
    seen_keys.add(key)
    db.session.add(ClassSchedule(
        person_id=person_id,
        semester=item.get("semester"),
        week_no=item.get("week_no"),
        weekday=item.get("weekday"),
        start_section=item.get("start_section"),
        end_section=item.get("end_section"),
        start_time=item.get("start_time"),
        end_time=item.get("end_time"),
        course_name=item.get("course_name"),
        classroom=item.get("classroom"),
        teacher=item.get("teacher"),
        source_type=item.get("source_type") or "excel",
    ))
    return "imported"


@bp.get("/class-schedules")
def list_class_schedules():
    query = ClassSchedule.query.order_by(ClassSchedule.weekday, ClassSchedule.start_section)
    person_id = request.args.get("person_id")
    semester = request.args.get("semester")
    week_no = request.args.get("week_no")
    if person_id:
        query = query.filter_by(person_id=person_id)
    if semester:
        query = query.filter_by(semester=semester)
    if week_no:
        query = query.filter_by(week_no=week_no)
    return paginate(query)


@bp.post("/class-schedules")
def create_class_schedule():
    data = request.get_json(silent=True) or {}
    schedule = ClassSchedule(**{field: data.get(field) for field in [
        "person_id",
        "semester",
        "week_no",
        "weekday",
        "start_section",
        "end_section",
        "start_time",
        "end_time",
        "course_name",
        "classroom",
        "teacher",
        "source_type",
    ]})
    schedule.source_type = schedule.source_type or "manual"
    db.session.add(schedule)
    write_sync("class_schedule", "class_schedule", "schedule", "create")
    write_operation("create_class_schedule", f"新增课表：人员 {schedule.person_id}")
    db.session.commit()
    return ok(schedule.to_dict(), "创建成功")


@bp.put("/class-schedules/<int:schedule_id>")
def update_class_schedule(schedule_id):
    schedule = ClassSchedule.query.get_or_404(schedule_id)
    data = request.get_json(silent=True) or {}
    for field in [
        "person_id",
        "semester",
        "week_no",
        "weekday",
        "start_section",
        "end_section",
        "start_time",
        "end_time",
        "course_name",
        "classroom",
        "teacher",
        "source_type",
    ]:
        if field in data:
            setattr(schedule, field, data[field])
    write_sync("class_schedule", "class_schedule", "schedule", "update")
    write_operation("update_class_schedule", f"修改课表：{schedule.id}")
    db.session.commit()
    return ok(schedule.to_dict(), "更新成功")


@bp.delete("/class-schedules/<int:schedule_id>")
def delete_class_schedule(schedule_id):
    schedule = ClassSchedule.query.get_or_404(schedule_id)
    ClassScheduleLeaveRequest.query.filter_by(class_schedule_id=schedule.id).delete()
    db.session.delete(schedule)
    write_sync("class_schedule", "class_schedule", "schedule", "delete")
    write_operation("delete_class_schedule", f"删除课表：{schedule.id}")
    db.session.commit()
    return ok(message="删除成功")


@bp.post("/class-schedules/batch-delete")
def batch_delete_class_schedules():
    data = request.get_json(silent=True) or {}
    ids = [int(item) for item in data.get("ids", []) if item]
    if not ids:
        return fail("请选择要删除的数据")
    ClassScheduleLeaveRequest.query.filter(ClassScheduleLeaveRequest.class_schedule_id.in_(ids)).delete(
        synchronize_session=False
    )
    deleted = ClassSchedule.query.filter(ClassSchedule.id.in_(ids)).delete(synchronize_session=False)
    write_sync("class_schedule", "class_schedule", "schedule", "batch_delete")
    write_operation("batch_delete_class_schedules", f"批量删除课表 {deleted} 条")
    db.session.commit()
    return ok({"deleted": deleted}, "批量删除成功")


@bp.post("/class-schedules/check-conflict")
def check_class_schedule_conflict():
    data = request.get_json(silent=True) or {}
    conflict = has_class_conflict(
        data.get("person_id"),
        data.get("weekday"),
        data.get("start_section"),
        data.get("end_section"),
        data.get("semester"),
        data.get("week_no"),
    )
    return ok({"conflict": conflict, "message": "该人员当前时间有课，不能安排" if conflict else "无课表冲突"})


@bp.post("/class-schedules/import")
def import_class_schedules():
    file = request.files.get("file")
    if not file:
        return fail("请上传 Excel 文件")
    sheets = read_workbook_sheets(file)
    lookups = person_lookup()
    imported = 0
    skipped = 0
    failed = 0
    seen_keys = set()

    rows = []
    if "课表明细" in sheets:
        rows.extend(sheets["课表明细"])
    else:
        first_rows = next(iter(sheets.values()), [])
        rows.extend(first_rows)
    rows.extend(sheets.get("AI识别明细", []))

    for row in rows:
        person_id = resolve_person_id(row, lookups)
        ai_items = parse_ai_items(pick(row, "AI识别JSON", "AI原始识别JSON", "recognize_result"))
        if ai_items:
            base_item = build_schedule_item(row, source_type="image")
            for ai_item in ai_items:
                item = merge_schedule_item(base_item, build_schedule_item(ai_item, source_type="image"))
                item["source_type"] = "image"
                result = add_schedule_from_item(person_id, item, seen_keys)
                imported += result == "imported"
                skipped += result == "skipped"
                failed += result == "failed"
            continue

        item = build_schedule_item(row, source_type="excel")
        result = add_schedule_from_item(person_id, item, seen_keys)
        imported += result == "imported"
        skipped += result == "skipped"
        failed += result == "failed"

    for row in sheets.get("AI识别记录", []):
        person_id = resolve_person_id(row, lookups)
        base_item = build_schedule_item(row, source_type="image")
        for ai_item in parse_ai_items(pick(row, "AI原始识别JSON", "AI识别JSON", "recognize_result")):
            item = merge_schedule_item(base_item, build_schedule_item(ai_item, source_type="image"))
            item["source_type"] = "image"
            result = add_schedule_from_item(person_id, item, seen_keys)
            imported += result == "imported"
            skipped += result == "skipped"
            failed += result == "failed"

    write_sync("class_schedule", "class_schedule", "schedule", "import")
    write_operation("import_class_schedules", f"导入课表 {imported} 条，跳过 {skipped} 条，失败 {failed} 条")
    db.session.commit()
    return ok({"imported": imported, "skipped": skipped, "failed": failed}, "导入成功")


@bp.get("/class-schedules/export")
def export_class_schedules():
    schedules = ClassSchedule.query.order_by(ClassSchedule.person_id, ClassSchedule.weekday, ClassSchedule.start_section).all()
    headers = ["姓名", "人员ID", "手机号", "学号", "学年学期", "周次", "星期", "星期名称", "开始节次", "结束节次", "开始时间", "结束时间", "课程名称", "上课地点", "任课教师", "来源"]
    weekday_names = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    rows = []
    for item in schedules:
        person = item.person
        rows.append([
            person.name if person else "",
            item.person_id,
            person.phone if person else "",
            person.student_no if person else "",
            item.semester,
            item.week_no,
            item.weekday,
            weekday_names[item.weekday] if item.weekday and 1 <= item.weekday <= 7 else "",
            item.start_section,
            item.end_section,
            item.start_time,
            item.end_time,
            item.course_name,
            item.classroom,
            item.teacher,
            source_label(item.source_type),
        ])

    record_headers = ["识别记录ID", "姓名", "人员ID", "手机号", "文件类型", "识别状态", "创建时间", "AI原始识别JSON"]
    record_rows = []
    detail_headers = ["识别记录ID", "姓名", "人员ID", "手机号", "学年学期", "周次", "星期", "星期名称", "开始节次", "结束节次", "开始时间", "结束时间", "课程名称", "上课地点", "任课教师", "来源"]
    detail_rows = []
    records = ScheduleUploadRecord.query.order_by(ScheduleUploadRecord.id.desc()).all()
    for record in records:
        person = Person.query.get(record.person_id)
        record_rows.append([
            record.id,
            person.name if person else "",
            record.person_id,
            person.phone if person else "",
            record.file_type,
            upload_status_label(record.recognize_status),
            record.created_at.strftime("%Y-%m-%d %H:%M:%S") if record.created_at else "",
            record.recognize_result or "",
        ])
        for ai_item in parse_ai_items(record.recognize_result):
            weekday = to_int(ai_item.get("weekday"))
            detail_rows.append([
                record.id,
                person.name if person else "",
                record.person_id,
                person.phone if person else "",
                ai_item.get("semester"),
                ai_item.get("week_no"),
                weekday,
                weekday_names[weekday] if weekday and 1 <= weekday <= 7 else "",
                ai_item.get("start_section"),
                ai_item.get("end_section"),
                ai_item.get("start_time"),
                ai_item.get("end_time"),
                ai_item.get("course_name"),
                ai_item.get("classroom"),
                ai_item.get("teacher"),
                "图片识别",
            ])
    detail_rows.sort(key=lambda row: (row[2] or 0, row[5] or 0, row[6] or 99, row[8] or 99, row[9] or 99))

    path = write_multi_sheet_workbook([
        {"title": "课表明细", "headers": headers, "rows": rows},
        {"title": "AI识别明细", "headers": detail_headers, "rows": detail_rows},
        {"title": "AI识别记录", "headers": record_headers, "rows": record_rows},
    ], "class_schedules")
    write_operation("export_class_schedules", "导出课表")
    db.session.commit()
    return send_export_file(path, "class_schedules.xlsx")


@bp.post("/class-schedules/upload-image")
def upload_schedule_image():
    file = request.files.get("file")
    person_id = request.form.get("person_id")
    current_user = getattr(g, "current_user", None)
    if current_user and current_user.role == "person":
        person_id = current_user.person_id
        task = active_submit_task()
        if not task:
            return fail("管理员还没有发布课表提交任务，暂时不能上传课表", 400)
        target_person_ids = task.to_dict().get("person_ids", [])
        if target_person_ids and int(person_id) not in target_person_ids:
            return fail("当前课表提交任务没有指定你上传", 403)
    if not file or not person_id:
        return fail("请上传文件并提供 person_id")
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "schedules"
    upload_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename).suffix
    filename = f"{uuid4().hex}{suffix}"
    path = upload_dir / filename
    file.save(path)
    record = ScheduleUploadRecord(
        person_id=person_id,
        file_url=str(path),
        file_type=suffix.lstrip("."),
        recognize_status="pending",
    )
    db.session.add(record)
    write_operation("upload_class_schedule_image", f"上传课表图片：人员 {person_id}")
    db.session.commit()
    return ok(record.to_dict(), "上传成功，等待识别")


@bp.post("/class-schedules/recognize")
def recognize_schedule_image():
    data = request.get_json(silent=True) or {}
    record = ScheduleUploadRecord.query.get_or_404(data.get("record_id"))
    current_user = getattr(g, "current_user", None)
    if current_user and current_user.role == "person" and record.person_id != current_user.person_id:
        return fail("不能识别其他人的课表", 403)
    if current_user and current_user.role == "person":
        allowed, message = validate_person_submit_permission(data.get("semester"), data.get("week_no"), current_user.person_id)
        if not allowed:
            return fail(message, 400)
    if not ai_configured():
        record.recognize_status = "failed"
        db.session.commit()
        return fail("AI未配置，不能识别课表图片。请先到系统管理 -> AI配置填写支持图片识别的模型。")
    try:
        ai_items = recognize_class_schedule_image(
            record.file_url,
            semester=data.get("semester"),
            week_no=data.get("week_no"),
        )
    except Exception as exc:
        record.recognize_status = "failed"
        db.session.commit()
        return fail(f"AI/OCR识别失败：{exc}")
    if not ai_items:
        record.recognize_status = "failed"
        db.session.commit()
        return fail("AI没有识别到课程块，请确认图片清晰、包含完整周课表，且模型支持图片输入。")
    record.recognize_status = "success"
    record.recognize_result = json.dumps(ai_items, ensure_ascii=False)
    db.session.commit()
    return ok({"record": record.to_dict(), "items": ai_items}, "AI/OCR识别完成，请确认结果")


@bp.post("/class-schedules/confirm")
def confirm_schedule_image():
    data = request.get_json(silent=True) or {}
    record = ScheduleUploadRecord.query.get_or_404(data.get("record_id"))
    current_user = getattr(g, "current_user", None)
    if current_user and current_user.role == "person" and record.person_id != current_user.person_id:
        return fail("不能确认其他人的课表", 403)
    items = sorted(data.get("items", []), key=schedule_item_sort_key)
    if current_user and current_user.role == "person":
        for item in items:
            allowed, message = validate_person_submit_permission(item.get("semester"), item.get("week_no"), current_user.person_id)
            if not allowed:
                return fail(message, 400)
    created = []
    for item in items:
        schedule = ClassSchedule(
            person_id=record.person_id,
            semester=item.get("semester"),
            week_no=item.get("week_no"),
            weekday=item.get("weekday"),
            start_section=item.get("start_section"),
            end_section=item.get("end_section"),
            start_time=item.get("start_time"),
            end_time=item.get("end_time"),
            course_name=item.get("course_name"),
            classroom=item.get("classroom"),
            teacher=item.get("teacher"),
            source_type="image",
        )
        db.session.add(schedule)
        created.append(schedule)
    record.recognize_status = "confirmed"
    write_sync("class_schedule", "schedule_upload_record", "schedule", "confirm_image")
    db.session.commit()
    return ok([item.to_dict() for item in created], "确认成功")


@bp.get("/class-schedules/upload-records/<int:record_id>/export")
def export_upload_record(record_id):
    record = ScheduleUploadRecord.query.get_or_404(record_id)
    person = Person.query.get(record.person_id)
    weekday_names = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    headers = ["识别记录ID", "姓名", "人员ID", "手机号", "学年学期", "周次", "星期", "星期名称", "开始节次", "结束节次", "开始时间", "结束时间", "课程名称", "上课地点", "任课教师", "来源"]
    rows = []
    for item in sorted(parse_ai_items(record.recognize_result), key=schedule_item_sort_key):
        weekday = to_int(item.get("weekday"))
        rows.append([
            record.id,
            person.name if person else "",
            record.person_id,
            person.phone if person else "",
            item.get("semester"),
            item.get("week_no"),
            weekday,
            weekday_names[weekday] if weekday and 1 <= weekday <= 7 else "",
            item.get("start_section"),
            item.get("end_section"),
            item.get("start_time"),
            item.get("end_time"),
            item.get("course_name"),
            item.get("classroom"),
            item.get("teacher"),
            "图片识别",
        ])
    path = write_multi_sheet_workbook([
        {"title": "AI识别明细", "headers": headers, "rows": rows},
        {"title": "AI识别记录", "headers": ["识别记录ID", "姓名", "人员ID", "文件类型", "识别状态", "创建时间", "AI原始识别JSON"], "rows": [[
            record.id,
            person.name if person else "",
            record.person_id,
            record.file_type,
            upload_status_label(record.recognize_status),
            record.created_at.strftime("%Y-%m-%d %H:%M:%S") if record.created_at else "",
            record.recognize_result or "",
        ]]},
    ], f"class_schedule_ai_record_{record.id}")
    write_operation("export_class_schedule_ai_record", f"导出课表AI识别结果：{record.id}")
    db.session.commit()
    return send_export_file(path, f"class_schedule_ai_record_{record.id}.xlsx")


@bp.get("/class-schedules/missing-persons")
def missing_schedule_persons():
    person_ids = {row[0] for row in db.session.query(ClassSchedule.person_id).distinct().all()}
    persons = Person.query.filter(Person.status == "enabled").all()
    missing = [person.to_dict() for person in persons if person.id not in person_ids]
    return ok(missing)
