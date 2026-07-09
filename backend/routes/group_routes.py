from flask import Blueprint, request

from extensions import db
from models import GroupMember, Person, ScheduleResult, WorkGroup
from services.log_service import write_operation, write_sync
from utils.response import ok, page_result


bp = Blueprint("groups", __name__, url_prefix="/api")


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.get("/groups")
def list_groups():
    query = WorkGroup.query.order_by(WorkGroup.id.desc())
    category_id = request.args.get("category_id")
    keyword = request.args.get("keyword")
    if category_id:
        query = query.filter_by(category_id=category_id)
    if keyword:
        query = query.filter(WorkGroup.group_name.like(f"%{keyword}%"))
    return paginate(query)


@bp.post("/groups")
def create_group():
    data = request.get_json(silent=True) or {}
    group = WorkGroup(
        group_name=data.get("group_name"),
        category_id=data.get("category_id"),
        leader_id=data.get("leader_id"),
        status=data.get("status", "enabled"),
        remark=data.get("remark"),
    )
    db.session.add(group)
    write_operation("create_group", f"新增小组：{group.group_name}")
    db.session.commit()
    return ok(group.to_dict(), "创建成功")


@bp.put("/groups/<int:group_id>")
def update_group(group_id):
    group = WorkGroup.query.get_or_404(group_id)
    data = request.get_json(silent=True) or {}
    for field in ["group_name", "category_id", "leader_id", "status", "remark"]:
        if field in data:
            setattr(group, field, data[field])
    write_sync("group", "work_group", "schedule", "update")
    write_operation("update_group", f"修改小组：{group.group_name}")
    db.session.commit()
    return ok(group.to_dict(), "更新成功")


@bp.delete("/groups/<int:group_id>")
def delete_group(group_id):
    group = WorkGroup.query.get_or_404(group_id)
    GroupMember.query.filter_by(group_id=group_id).delete()
    db.session.delete(group)
    write_operation("delete_group", f"删除小组：{group.group_name}")
    db.session.commit()
    return ok(message="删除成功")


@bp.post("/groups/batch-delete")
def batch_delete_groups():
    data = request.get_json(silent=True) or {}
    ids = [int(item) for item in data.get("ids", []) if item]
    if not ids:
        return ok({"deleted": 0}, "请选择要删除的数据")
    GroupMember.query.filter(GroupMember.group_id.in_(ids)).delete(synchronize_session=False)
    groups = WorkGroup.query.filter(WorkGroup.id.in_(ids)).all()
    for group in groups:
        db.session.delete(group)
    write_operation("batch_delete_groups", f"批量删除小组 {len(groups)} 条")
    db.session.commit()
    return ok({"deleted": len(groups)}, "批量删除成功")


@bp.get("/groups/<int:group_id>/members")
def group_members(group_id):
    members = GroupMember.query.filter_by(group_id=group_id).all()
    return ok([member.to_dict() for member in members])


@bp.post("/groups/<int:group_id>/members")
def add_group_member(group_id):
    data = request.get_json(silent=True) or {}
    person_id = data.get("person_id")
    member = GroupMember(group_id=group_id, person_id=person_id, role=data.get("role", "member"))
    db.session.add(member)
    write_sync("group_member", "group_member", "schedule", "add_member")
    write_operation("add_group_member", f"小组 {group_id} 添加成员 {person_id}")
    db.session.commit()
    return ok(member.to_dict(), "添加成功")


@bp.delete("/groups/<int:group_id>/members/<int:person_id>")
def remove_group_member(group_id, person_id):
    GroupMember.query.filter_by(group_id=group_id, person_id=person_id).delete()
    write_sync("group_member", "group_member", "schedule", "remove_member")
    write_operation("remove_group_member", f"小组 {group_id} 移除成员 {person_id}")
    db.session.commit()
    return ok(message="移除成功")


@bp.get("/groups/<int:group_id>/stats")
def group_stats(group_id):
    member_ids = [m.person_id for m in GroupMember.query.filter_by(group_id=group_id).all()]
    task_count = ScheduleResult.query.filter(ScheduleResult.person_id.in_(member_ids)).count() if member_ids else 0
    return ok({"member_count": len(member_ids), "task_count": task_count})
