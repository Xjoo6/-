from flask import Blueprint, current_app, g, request
from datetime import datetime

from extensions import db
from models import ScheduleGenerationConfig, ScheduleResult, ScheduleTask, SemesterWeek, Template
from services.duty_table_service import build_duty_table
from services.ai_service import ai_configured
from services.export_service import send_export_file, write_duty_table_excel, write_duty_table_pdf, write_schedule_pdf, write_work_template_excel, write_workbook
from services.log_service import write_operation
from services.schedule_service import check_schedule_conflicts, generate_ai_schedule, generate_rule_schedule, mock_ai_schedule
from utils.model import json_dumps, json_loads
from utils.response import fail, ok
from utils.response import page_result


bp = Blueprint("schedules", __name__, url_prefix="/api")


def parse_date(value):
    if not value:
        return None
    if hasattr(value, "year"):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


def apply_week_scope(data):
    payload = dict(data or {})
    week_id = payload.get("week_id")
    if not week_id:
        return payload
    week = SemesterWeek.query.get(week_id)
    if not week:
        raise ValueError("选择的周次不存在")
    payload["week_id"] = week.id
    payload["semester"] = week.semester
    payload["week_no"] = week.week_no
    payload["start_date"] = week.start_date.isoformat() if week.start_date else ""
    payload["end_date"] = week.end_date.isoformat() if week.end_date else ""
    return payload


@bp.get("/schedules")
def list_schedule_tasks():
    query = ScheduleTask.query.order_by(ScheduleTask.id.desc())
    status = request.args.get("status")
    task_type = request.args.get("task_type")
    keyword = request.args.get("keyword")
    if status:
        query = query.filter_by(status=status)
    if task_type:
        query = query.filter_by(task_type=task_type)
    if keyword:
        query = query.filter(ScheduleTask.task_name.like(f"%{keyword}%"))
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.post("/schedules/manual")
def manual_schedule():
    try:
        data = apply_week_scope(request.get_json(silent=True) or {})
        current_user = getattr(g, "current_user", None)
        task = ScheduleTask(
            task_name=data.get("task_name", "????"),
            template_id=data.get("template_id"),
            task_type=data.get("task_type", "work"),
            schedule_mode="manual",
            start_date=parse_date(data.get("start_date")),
            end_date=parse_date(data.get("end_date")),
            status="draft",
            created_by=current_user.id if current_user else data.get("operator_id"),
        )
        db.session.add(task)
        db.session.flush()
        db.session.add(ScheduleGenerationConfig(
            task_id=task.id,
            schedule_mode="manual",
            payload=json_dumps(data),
            created_by=task.created_by,
        ))
        for item in data.get("results", []):
            db.session.add(ScheduleResult(
                task_id=task.id,
                date=parse_date(item.get("date")),
                weekday=item.get("weekday"),
                time_slot=item.get("time_slot"),
                start_section=item.get("start_section"),
                end_section=item.get("end_section"),
                position_name=item.get("position_name"),
                location_id=item.get("location_id"),
                person_id=item.get("person_id"),
                phone=item.get("phone"),
                remark=item.get("remark"),
                member_input_required=bool(item.get("member_input_required")),
            ))
        write_operation("manual_schedule", f"???????{task.task_name}", data.get("operator_id"))
        db.session.commit()
        return ok(task.to_dict(), "????")
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("manual schedule save failed")
        return fail(f"???????{exc}", 500)


@bp.post("/schedules/rule-generate")
def rule_generate():
    try:
        result = generate_rule_schedule(apply_week_scope(request.get_json(silent=True) or {}))
        write_operation("rule_generate_schedule", f"规则生成排班：{result['task']['task_name']}")
        return ok(result, "生成成功")
    except ValueError as exc:
        return fail(str(exc))


@bp.post("/schedules/ai-generate")
def ai_generate():
    try:
        message = "AI排班生成成功" if ai_configured() else "AI未配置，已使用规则引擎模拟AI排班"
        return ok(mock_ai_schedule(apply_week_scope(request.get_json(silent=True) or {}), fill=False), message)
    except ValueError as exc:
        return fail(str(exc))


@bp.post("/schedules/ai-fill")
def ai_fill():
    try:
        message = "AI补全排班生成成功" if ai_configured() else "AI未配置，已使用规则引擎模拟AI补全"
        return ok(mock_ai_schedule(apply_week_scope(request.get_json(silent=True) or {}), fill=True), message)
    except ValueError as exc:
        return fail(str(exc))


@bp.post("/schedules/check-conflict")
def check_conflict():
    data = request.get_json(silent=True) or {}
    conflicts = check_schedule_conflicts(data.get("task_id"))
    return ok({"conflicts": conflicts, "count": len(conflicts)})


@bp.get("/schedules/<int:task_id>")
def get_schedule_task(task_id):
    task = ScheduleTask.query.get_or_404(task_id)
    return ok(task.to_dict())


@bp.delete("/schedules/<int:task_id>")
def delete_schedule_task(task_id):
    task = ScheduleTask.query.get_or_404(task_id)
    ScheduleGenerationConfig.query.filter_by(task_id=task_id).delete()
    ScheduleResult.query.filter_by(task_id=task_id).delete()
    db.session.delete(task)
    write_operation("delete_schedule_task", f"删除排班任务：{task.task_name}")
    db.session.commit()
    return ok(message="删除成功")


@bp.post("/schedules/batch-delete")
def batch_delete_schedule_tasks():
    data = request.get_json(silent=True) or {}
    ids = data.get("ids") or []
    ids = [int(item) for item in ids if item]
    if not ids:
        return fail("请选择要删除的排班任务")

    tasks = ScheduleTask.query.filter(ScheduleTask.id.in_(ids)).all()
    if not tasks:
        return fail("没有找到要删除的排班任务")

    task_ids = [task.id for task in tasks]
    task_names = "、".join([task.task_name for task in tasks[:5]])
    ScheduleGenerationConfig.query.filter(ScheduleGenerationConfig.task_id.in_(task_ids)).delete(synchronize_session=False)
    ScheduleResult.query.filter(ScheduleResult.task_id.in_(task_ids)).delete(synchronize_session=False)
    ScheduleTask.query.filter(ScheduleTask.id.in_(task_ids)).delete(synchronize_session=False)
    write_operation("batch_delete_schedule_tasks", f"批量删除排班任务 {len(task_ids)} 个：{task_names}")
    db.session.commit()
    return ok({"deleted": len(task_ids)}, "删除成功")


@bp.post("/schedules/<int:task_id>/copy")
def copy_schedule_task(task_id):
    source = ScheduleTask.query.get_or_404(task_id)
    data = request.get_json(silent=True) or {}
    current_user = getattr(g, "current_user", None)
    source_results = ScheduleResult.query.filter_by(task_id=task_id).order_by(ScheduleResult.id).all()
    source_start = source.start_date or next((item.date for item in source_results if item.date), None)
    new_start = parse_date(data.get("start_date")) or source.start_date
    day_delta = new_start - source_start if new_start and source_start else None
    explicit_end = parse_date(data.get("end_date"))
    new_end = explicit_end
    if not new_end and source.end_date and day_delta:
        new_end = source.end_date + day_delta
    if not new_end:
        new_end = source.end_date

    new_task = ScheduleTask(
        task_name=data.get("task_name") or f"{source.task_name}-copy",
        template_id=source.template_id,
        task_type=source.task_type,
        schedule_mode=source.schedule_mode,
        start_date=new_start,
        end_date=new_end,
        status="draft",
        created_by=current_user.id if current_user else source.created_by,
    )
    db.session.add(new_task)
    db.session.flush()
    source_config = ScheduleGenerationConfig.query.filter_by(task_id=task_id).first()
    if source_config:
        payload = source_config.to_dict().get("payload") or {}
        payload.update({
            "task_name": new_task.task_name,
            "start_date": new_task.start_date.isoformat() if new_task.start_date else payload.get("start_date"),
            "end_date": new_task.end_date.isoformat() if new_task.end_date else payload.get("end_date"),
        })
        db.session.add(ScheduleGenerationConfig(
            task_id=new_task.id,
            schedule_mode=source_config.schedule_mode,
            payload=json_dumps(payload),
            created_by=new_task.created_by,
        ))

    for item in source_results:
        db.session.add(ScheduleResult(
            task_id=new_task.id,
            date=item.date + day_delta if item.date and day_delta else item.date,
            weekday=item.weekday,
            time_slot=item.time_slot,
            start_section=item.start_section,
            end_section=item.end_section,
            position_name=item.position_name,
            location_id=item.location_id,
            person_id=item.person_id,
            phone=item.phone,
            conflict_status=item.conflict_status,
            conflict_reason=item.conflict_reason,
            remark=item.remark,
            member_input_required=item.member_input_required,
            member_input_content=item.member_input_content,
            member_input_file_url=item.member_input_file_url,
            member_input_submitted_at=item.member_input_submitted_at,
            status="draft",
        ))

    write_operation("copy_schedule_task", f"copy schedule task: {source.task_name} -> {new_task.task_name}", new_task.created_by)
    db.session.commit()
    return ok(new_task.to_dict(), "复制成功")


@bp.get("/schedules/<int:task_id>/generation-config")
def get_schedule_generation_config(task_id):
    ScheduleTask.query.get_or_404(task_id)
    config = ScheduleGenerationConfig.query.filter_by(task_id=task_id).first()
    if not config:
        return fail("该排班任务没有保存生成配置")
    return ok(config.to_dict())


@bp.post("/schedules/<int:task_id>/regenerate")
def regenerate_schedule_task(task_id):
    source = ScheduleTask.query.get_or_404(task_id)
    config = ScheduleGenerationConfig.query.filter_by(task_id=task_id).first()
    if not config:
        return fail("该排班任务没有保存生成配置，无法重新生成")
    if config.schedule_mode == "manual":
        return fail("人工排班请使用复制功能；规则/AI排班支持重新生成")

    data = request.get_json(silent=True) or {}
    payload = config.to_dict().get("payload") or {}
    payload["task_name"] = data.get("task_name") or f"{source.task_name}-regenerated"
    if "start_date" in data:
        payload["start_date"] = data.get("start_date")
    if "end_date" in data:
        payload["end_date"] = data.get("end_date")
    current_user = getattr(g, "current_user", None)
    operator_id = current_user.id if current_user else source.created_by

    try:
        if config.schedule_mode == "ai":
            result = mock_ai_schedule(payload, operator_id=operator_id, fill=False)
        elif config.schedule_mode == "ai_fill":
            result = mock_ai_schedule(payload, operator_id=operator_id, fill=True)
        else:
            result = generate_rule_schedule(payload, operator_id=operator_id, schedule_mode=config.schedule_mode)
    except ValueError as exc:
        return fail(str(exc))

    write_operation("regenerate_schedule_task", f"regenerate schedule task: {source.task_name}", operator_id)
    db.session.commit()
    return ok(result, "重新生成成功")


@bp.get("/schedules/<int:task_id>/results")
def get_schedule_results(task_id):
    results = ScheduleResult.query.filter_by(task_id=task_id).order_by(
        ScheduleResult.date,
        ScheduleResult.weekday,
        ScheduleResult.start_section,
        ScheduleResult.id,
    ).all()
    return ok([result.to_dict() for result in results])


@bp.get("/schedules/<int:task_id>/duty-table")
def get_duty_table(task_id):
    return ok(build_duty_table(task_id))


@bp.put("/schedules/results/<int:result_id>")
def update_schedule_result(result_id):
    result = ScheduleResult.query.get_or_404(result_id)
    data = request.get_json(silent=True) or {}
    for field in [
        "date",
        "weekday",
        "time_slot",
        "start_section",
        "end_section",
        "position_name",
        "location_id",
        "person_id",
        "phone",
        "remark",
        "status",
        "member_input_required",
        "member_input_content",
        "member_input_file_url",
    ]:
        if field in data:
            setattr(result, field, parse_date(data[field]) if field == "date" else data[field])
    write_operation("update_schedule_result", f"人工调整排班结果：{result.id}")
    db.session.commit()
    return ok(result.to_dict(), "更新成功")


@bp.post("/schedules/<int:task_id>/publish")
def publish_schedule(task_id):
    task = ScheduleTask.query.get_or_404(task_id)
    conflicts = check_schedule_conflicts(task_id)
    if conflicts:
        return fail("存在冲突，不能发布", data={"conflicts": conflicts})
    task.status = "published"
    ScheduleResult.query.filter_by(task_id=task_id).update({"status": "published"})
    write_operation("publish_schedule", f"发布排班：{task.task_name}")
    db.session.commit()
    return ok(task.to_dict(), "发布成功")


@bp.get("/schedules/<int:task_id>/export-excel")
def export_schedule_excel(task_id):
    task = ScheduleTask.query.get_or_404(task_id)
    results = ScheduleResult.query.filter_by(task_id=task_id).order_by(
        ScheduleResult.weekday,
        ScheduleResult.start_section,
        ScheduleResult.time_slot,
        ScheduleResult.id,
    ).all()
    if task.task_type == "work":
        template = Template.query.get(task.template_id) if task.template_id else None
        config = json_loads(template.work_config if template else None, {})
        if not isinstance(config, dict):
            config = {}
        path = write_work_template_excel(task.task_name, config, results, f"schedule_{task_id}")
        write_operation("export_schedule_excel", f"???????????{task.task_name}")
        db.session.commit()
        return send_export_file(path, f"schedule_{task_id}.xlsx")
    if task.task_type == "duty":
        data = build_duty_table(task_id)
        path = write_duty_table_excel(
            data["task"]["task_name"],
            data["time_slots"],
            data["weekdays"],
            data["matrix"],
            data["contacts"],
            f"schedule_{task_id}",
        )
        write_operation("export_schedule_excel", f"??????????{task.task_name}")
        db.session.commit()
        return send_export_file(path, f"schedule_{task_id}.xlsx")
    headers = ["日期", "星期", "时间段", "开始节次", "结束节次", "岗位", "地点", "人员", "手机号", "学院", "班级", "学号", "状态", "冲突原因", "备注"]
    headers = [
        "日期", "星期", "时间段", "开始节次", "结束节次", "岗位", "地点", "人员",
        "手机号", "学院", "班级", "学号", "状态", "冲突原因", "备注",
        "成员填写内容", "成员附件", "成员提交时间",
    ]
    rows = []
    for item in results:
        person = item.person
        rows.append([
            item.date.isoformat() if item.date else "",
            item.weekday,
            item.time_slot,
            item.start_section,
            item.end_section,
            item.position_name,
            item.location.location_name if item.location else "",
            person.name if person else "",
            item.phone or (person.phone if person else ""),
            person.college if person else "",
            person.class_name if person else "",
            person.student_no if person else "",
            item.conflict_status,
            item.conflict_reason,
            item.remark,
            item.member_input_content or "",
            item.member_input_file_url or "",
            item.member_input_submitted_at.strftime("%Y-%m-%d %H:%M:%S") if item.member_input_submitted_at else "",
        ])
    path = write_workbook(task.task_name[:31], headers, rows, f"schedule_{task_id}")
    write_operation("export_schedule_excel", f"导出排班Excel：{task.task_name}")
    db.session.commit()
    return send_export_file(path, f"schedule_{task_id}.xlsx")


@bp.get("/schedules/<int:task_id>/export-duty-excel")
def export_duty_excel(task_id):
    data = build_duty_table(task_id)
    path = write_duty_table_excel(
        data["task"]["task_name"],
        data["time_slots"],
        data["weekdays"],
        data["matrix"],
        data["contacts"],
        f"duty_table_{task_id}",
    )
    write_operation("export_duty_excel", f"导出值班表：{data['task']['task_name']}")
    db.session.commit()
    return send_export_file(path, f"duty_table_{task_id}.xlsx")


@bp.get("/schedules/<int:task_id>/export-pdf")
def export_schedule_pdf(task_id):
    task = ScheduleTask.query.get_or_404(task_id)
    if task.task_type == "duty":
        data = build_duty_table(task_id)
        path = write_duty_table_pdf(data, f"schedule_{task_id}")
        write_operation("export_schedule_pdf", f"导出值班表PDF：{task.task_name}")
        db.session.commit()
        return send_export_file(path, f"schedule_{task_id}.pdf")

    results = ScheduleResult.query.filter_by(task_id=task_id).order_by(
        ScheduleResult.weekday,
        ScheduleResult.start_section,
        ScheduleResult.time_slot,
        ScheduleResult.id,
    ).all()
    headers = ["星期", "时间段", "岗位", "地点", "人员", "手机号", "备注"]
    rows = []
    for item in results:
        rows.append([
            str(item.weekday or ""),
            item.time_slot or "",
            item.position_name or "",
            item.location.location_name if item.location else "",
            item.person.name if item.person else "",
            item.phone or (item.person.phone if item.person else ""),
            item.remark or item.conflict_reason or "",
        ])
    path = write_schedule_pdf(task.task_name, headers, rows, f"schedule_{task_id}")
    write_operation("export_schedule_pdf", f"导出排班PDF：{task.task_name}")
    db.session.commit()
    return send_export_file(path, f"schedule_{task_id}.pdf")
