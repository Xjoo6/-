from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, g, request

from extensions import db
from models import AbnormalRecord, InspectionAssignment, InspectionResult, InspectionTask
from services.inspection_service import generate_inspection_task, submit_inspection_result
from services.log_service import write_operation
from utils.response import fail, ok


bp = Blueprint("inspections", __name__, url_prefix="/api")


@bp.post("/inspections/generate")
def generate_inspection():
    try:
        result = generate_inspection_task(request.get_json(silent=True) or {})
        write_operation("generate_inspection", f"生成巡检任务：{result['task']['task_name']}")
        return ok(result, "生成成功")
    except ValueError as exc:
        return fail(str(exc))


@bp.get("/inspections")
def list_inspections():
    tasks = InspectionTask.query.order_by(InspectionTask.id.desc()).all()
    return ok([task.to_dict() for task in tasks])


@bp.get("/inspections/<int:task_id>")
def get_inspection(task_id):
    task = InspectionTask.query.get_or_404(task_id)
    assignments = InspectionAssignment.query.filter_by(inspection_task_id=task_id).all()
    return ok({"task": task.to_dict(), "assignments": [item.to_dict() for item in assignments]})


@bp.get("/inspections/<int:task_id>/results")
def get_inspection_results(task_id):
    results = InspectionResult.query.filter_by(inspection_task_id=task_id).all()
    return ok([item.to_dict() for item in results])


@bp.delete("/inspections/<int:task_id>")
def delete_inspection(task_id):
    try:
        task = InspectionTask.query.get_or_404(task_id)
        task_name = task.task_name
        AbnormalRecord.query.filter_by(inspection_task_id=task_id).delete(synchronize_session=False)
        InspectionResult.query.filter_by(inspection_task_id=task_id).delete(synchronize_session=False)
        InspectionAssignment.query.filter_by(inspection_task_id=task_id).delete(synchronize_session=False)
        db.session.delete(task)
        write_operation("delete_inspection", f"删除巡检任务：{task_name}")
        db.session.commit()
        return ok(message="删除成功")
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("delete inspection failed")
        return fail(f"删除巡检任务失败：{exc}", 500)


@bp.post("/inspections/<int:task_id>/open")
def open_inspection(task_id):
    task = InspectionTask.query.get_or_404(task_id)
    task.status = "open"
    write_operation("open_inspection", f"开启巡检任务：{task.task_name}")
    db.session.commit()
    return ok(task.to_dict(), "已开启")


@bp.post("/inspections/<int:task_id>/close")
def close_inspection(task_id):
    task = InspectionTask.query.get_or_404(task_id)
    task.status = "closed"
    write_operation("close_inspection", f"关闭巡检任务：{task.task_name}")
    db.session.commit()
    return ok(task.to_dict(), "已关闭")


@bp.post("/inspections/<int:task_id>/submit-result")
def submit_result(task_id):
    payload = request.get_json(silent=True) or {}
    task = InspectionTask.query.get_or_404(task_id)
    if task.status == "closed":
        return fail("巡检任务已关闭，不能记录或修改", 400)
    current_user = getattr(g, "current_user", None)
    if current_user and current_user.role == "person":
        payload["person_id"] = current_user.person_id
        assignment = InspectionAssignment.query.filter_by(
            inspection_task_id=task_id,
            location_id=payload.get("location_id"),
            person_id=current_user.person_id,
        ).first()
        if not assignment:
            return fail("不能提交未分配给自己的巡检任务", 403)
    try:
        result = submit_inspection_result(task_id, payload)
        write_operation("submit_inspection_result", f"提交巡检结果：任务 {task_id}")
        db.session.commit()
        return ok(result, "提交成功")
    except ValueError as exc:
        db.session.rollback()
        return fail(str(exc), 400)
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception("submit inspection result failed")
        return fail(f"提交巡检结果失败：{exc}", 500)


@bp.post("/inspections/upload-image")
def upload_inspection_image():
    file = request.files.get("file")
    if not file:
        return fail("请上传图片文件")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".gif", ".webp"}:
        return fail("仅支持 jpg、png、gif、webp 图片")
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "inspection"
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{suffix}"
    path = upload_dir / filename
    file.save(path)
    url = f"/uploads/inspection/{filename}"
    write_operation("upload_inspection_image", f"上传巡检图片：{filename}")
    db.session.commit()
    return ok({"url": url, "filename": filename}, "上传成功")
