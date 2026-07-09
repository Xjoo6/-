from flask import request

from extensions import db
from models import OperationLog, SyncLog


def write_operation(operation_type, content, operator_id=None, result="success"):
    log = OperationLog(
        operator_id=operator_id,
        operation_type=operation_type,
        operation_content=content,
        ip_address=request.remote_addr if request else None,
        result=result,
    )
    db.session.add(log)
    return log


def write_sync(sync_type, source_table, target_module, operation, operator_id=None, result="success"):
    log = SyncLog(
        sync_type=sync_type,
        source_table=source_table,
        target_module=target_module,
        operation=operation,
        operator_id=operator_id,
        result=result,
    )
    db.session.add(log)
    return log
