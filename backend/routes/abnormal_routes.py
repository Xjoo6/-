from flask import Blueprint, request
from sqlalchemy import or_

from extensions import db
from models import AbnormalRecord, InspectionAssignment, InspectionTask
from services.export_service import send_export_file, write_workbook
from services.log_service import write_operation
from utils.response import ok, page_result


bp = Blueprint("abnormal", __name__, url_prefix="/api")


def abnormal_query():
    query = AbnormalRecord.query.order_by(AbnormalRecord.id.desc())
    if request.args.get("unlinked"):
        query = query.filter(AbnormalRecord.inspection_task_id.is_(None))
    for field in ["inspection_task_id", "location_id", "person_id", "process_status"]:
        value = request.args.get(field)
        if value:
            query = query.filter(getattr(AbnormalRecord, field) == value)
    check_item_name = request.args.get("check_item_name")
    if check_item_name:
        query = query.filter(AbnormalRecord.check_item_name == check_item_name)
    keyword = request.args.get("keyword")
    if keyword:
        pattern = f"%{keyword}%"
        query = query.filter(or_(
            AbnormalRecord.check_item_name.like(pattern),
            AbnormalRecord.abnormal_desc.like(pattern),
            AbnormalRecord.remark.like(pattern),
        ))
    return query


@bp.get("/abnormal-records/periods")
def list_abnormal_periods():
    records = AbnormalRecord.query.order_by(AbnormalRecord.created_at.desc(), AbnormalRecord.id.desc()).all()
    submitted_task_ids = {
        item.inspection_task_id
        for item in InspectionAssignment.query.filter_by(status="submitted").all()
        if item.inspection_task_id
    }
    task_ids = {item.inspection_task_id for item in records if item.inspection_task_id} | submitted_task_ids
    tasks = {item.id: item for item in InspectionTask.query.filter(InspectionTask.id.in_(task_ids)).all()} if task_ids else {}
    submitted_counts = {}
    if task_ids:
        submitted_assignments = InspectionAssignment.query.filter(
            InspectionAssignment.inspection_task_id.in_(task_ids),
            InspectionAssignment.status == "submitted",
        ).all()
        for assignment in submitted_assignments:
            submitted_counts[assignment.inspection_task_id] = submitted_counts.get(assignment.inspection_task_id, 0) + 1
    grouped = {}

    def ensure_row(task_id, record=None):
        key = task_id or "unlinked"
        if key in grouped:
            return grouped[key]
        task = tasks.get(task_id)
        grouped[key] = {
            "inspection_task_id": task_id,
            "task_name": task.task_name if task else "未关联巡检任务",
            "task_status": task.status if task else "",
            "created_at": task.created_at.isoformat(sep=" ") if task and task.created_at else "",
            "latest_abnormal_at": record.created_at.isoformat(sep=" ") if record and record.created_at else "",
            "submitted_count": submitted_counts.get(task_id, 0),
            "total": 0,
            "pending": 0,
            "processing": 0,
            "done": 0,
            "closed": 0,
        }
        return grouped[key]

    for task_id in submitted_task_ids:
        ensure_row(task_id)

    for record in records:
        row = ensure_row(record.inspection_task_id, record)
        if not row["latest_abnormal_at"] and record.created_at:
            row["latest_abnormal_at"] = record.created_at.isoformat(sep=" ")
        row["total"] += 1
        status = record.process_status or "pending"
        if status in row:
            row[status] += 1
    rows = sorted(
        grouped.values(),
        key=lambda item: item.get("latest_abnormal_at") or item.get("created_at") or "",
        reverse=True,
    )
    return ok(rows)


@bp.get("/abnormal-records")
def list_abnormal_records():
    query = abnormal_query()
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    task_ids = {item.inspection_task_id for item in pagination.items if item.inspection_task_id}
    tasks = {item.id: item for item in InspectionTask.query.filter(InspectionTask.id.in_(task_ids)).all()} if task_ids else {}
    rows = []
    for item in pagination.items:
        data = item.to_dict()
        task = tasks.get(item.inspection_task_id)
        data["task_name"] = task.task_name if task else ""
        data["task_status"] = task.status if task else ""
        rows.append(data)
    return ok(page_result(rows, pagination.total, page, page_size))


@bp.put("/abnormal-records/<int:record_id>")
def update_abnormal_record(record_id):
    record = AbnormalRecord.query.get_or_404(record_id)
    data = request.get_json(silent=True) or {}
    for field in ["process_status", "remark"]:
        if field in data:
            setattr(record, field, data[field])
    write_operation("update_abnormal_record", f"修改异常状态：{record.id}")
    db.session.commit()
    return ok(record.to_dict(), "更新成功")


@bp.get("/abnormal-records/export")
def export_abnormal_records():
    records = abnormal_query().all()
    task_ids = {item.inspection_task_id for item in records if item.inspection_task_id}
    tasks = {item.id: item for item in InspectionTask.query.filter(InspectionTask.id.in_(task_ids)).all()} if task_ids else {}
    headers = ["巡检任务", "地点", "异常项目", "巡检人员", "异常说明", "图片", "处理状态", "备注", "提交时间"]
    rows = []
    for item in records:
        task = tasks.get(item.inspection_task_id)
        rows.append([
            task.task_name if task else "",
            item.location.location_name if item.location else "",
            item.check_item_name,
            item.person.name if item.person else "",
            item.abnormal_desc,
            item.image_url,
            item.process_status,
            item.remark,
            item.created_at.isoformat() if item.created_at else "",
        ])
    path = write_workbook("异常记录", headers, rows, "abnormal_records")
    write_operation("export_abnormal_records", "导出异常记录")
    db.session.commit()
    return send_export_file(path, "abnormal_records.xlsx")
