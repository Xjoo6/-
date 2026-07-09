from flask import Blueprint, request

from models import OperationLog, SyncLog
from utils.response import ok, page_result


bp = Blueprint("logs", __name__, url_prefix="/api")


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.get("/sync-logs")
def sync_logs():
    return paginate(SyncLog.query.order_by(SyncLog.id.desc()))


@bp.get("/operation-logs")
def operation_logs():
    return paginate(OperationLog.query.order_by(OperationLog.id.desc()))
