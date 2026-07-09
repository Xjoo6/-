from datetime import datetime
import re

from flask import Blueprint, current_app, request
from werkzeug.security import check_password_hash, generate_password_hash

from models import Person, RegistrationField, RegistrationRequest, User
from services.log_service import write_operation
from extensions import db
from utils.auth import create_token, get_current_user, login_required
from utils.model import json_dumps, json_loads
from utils.response import fail, ok, page_result


bp = Blueprint("auth", __name__, url_prefix="/api")


BUILTIN_REGISTRATION_FIELDS = {"name", "phone", "college", "class_name"}


def registration_field_query():
    return RegistrationField.query.order_by(RegistrationField.sort_order.asc(), RegistrationField.id.asc())


def normalize_options(value):
    if isinstance(value, list):
        raw_items = value
    elif isinstance(value, str):
        raw_items = re.split(r"[\n,，]", value)
    else:
        raw_items = []
    result = []
    for item in raw_items:
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return result


def normalize_field_key(value):
    key = (value or "").strip().lower()
    if not key:
        key = f"custom_{int(datetime.utcnow().timestamp() * 1000)}"
    if not re.match(r"^[a-z][a-z0-9_]{1,63}$", key):
        return None
    return key


def require_admin():
    current = get_current_user()
    if not current or current.role != "admin":
        return None, fail("无权限操作", 403)
    return current, None


@bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    username = payload.get("username")
    password = payload.get("password")
    user = User.query.filter_by(username=username).first()

    if not user or user.status != "enabled" or not check_password_hash(user.password, password or ""):
        write_operation("login", f"用户 {username} 登录失败", result="failed")
        db.session.commit()
        return fail("用户名或密码错误", 401)

    write_operation("login", f"用户 {username} 登录成功", operator_id=user.id)
    db.session.commit()
    expires = current_app.config.get("JWT_EXPIRES_HOURS", 8) * 60 * 60
    return ok({"user": user.to_dict(), "token": create_token(user, expires)})


@bp.get("/registration-config")
def registration_config():
    fields = [field.to_dict() for field in registration_field_query().filter_by(enabled=True).all()]
    return ok({"fields": fields})


@bp.post("/register")
def register():
    payload = request.get_json(silent=True) or {}
    student_no = (payload.get("student_no") or "").strip()
    password = payload.get("password") or ""
    fields = registration_field_query().filter_by(enabled=True).all()
    values = {field.field_key: (payload.get(field.field_key) or "").strip() for field in fields}
    extra_payload = payload.get("extra_fields") or {}
    extra_fields = {}

    if not student_no:
        return fail("请输入学号")
    if not password or len(password) < 6:
        return fail("密码至少6位")
    for field in fields:
        value = values.get(field.field_key, "")
        if field.required and not value:
            return fail(f"请填写{field.field_label}")
        options = json_loads(field.options, [])
        if value and field.field_type == "select" and options and value not in options:
            return fail(f"{field.field_label}不在可选范围内")
        if field.field_key not in BUILTIN_REGISTRATION_FIELDS:
            extra_fields[field.field_key] = value
    if isinstance(extra_payload, dict):
        for field in fields:
            if field.field_key in BUILTIN_REGISTRATION_FIELDS:
                continue
            value = str(extra_payload.get(field.field_key) or "").strip()
            if value:
                extra_fields[field.field_key] = value
    if User.query.filter_by(username=student_no).first():
        return fail("该学号已注册账号，请直接登录")
    if Person.query.filter_by(student_no=student_no).first():
        return fail("该学号已存在人员信息，请联系管理员开通账号")
    pending = RegistrationRequest.query.filter_by(student_no=student_no, status="pending").first()
    if pending:
        return fail("该学号已有待审核申请，请等待管理员审核")

    item = RegistrationRequest(
        student_no=student_no,
        password=generate_password_hash(password),
        name=values.get("name") or student_no,
        phone=values.get("phone"),
        college=values.get("college"),
        class_name=values.get("class_name"),
        extra_fields=json_dumps(extra_fields),
        status="pending",
    )
    db.session.add(item)
    write_operation("register_request", f"普通人员注册申请：{student_no}")
    db.session.commit()
    return ok({"id": item.id, "status": item.status}, "申请已提交，请等待管理员审核")


@bp.post("/logout")
def logout():
    return ok(message="已退出")


@bp.get("/user/info")
@login_required
def user_info():
    user = get_current_user()
    return ok(user.to_dict())


@bp.post("/user/change-password")
@login_required
def change_password():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    old_password = data.get("old_password")
    new_password = data.get("new_password")
    if not new_password or len(new_password) < 6:
        return fail("新密码至少6位")
    if not check_password_hash(user.password, old_password or ""):
        return fail("原密码错误")
    user.password = generate_password_hash(new_password)
    write_operation("change_password", f"用户 {user.username} 修改密码", operator_id=user.id)
    db.session.commit()
    return ok(message="密码修改成功")


@bp.post("/users/<int:user_id>/reset-password")
@login_required
def reset_password(user_id):
    current, error = require_admin()
    if error:
        return error
    user = User.query.get_or_404(user_id)
    data = request.get_json(silent=True) or {}
    new_password = data.get("new_password") or "123456"
    if len(new_password) < 6:
        return fail("新密码至少6位")
    user.password = generate_password_hash(new_password)
    write_operation("reset_password", f"重置用户 {user.username} 密码", operator_id=current.id)
    db.session.commit()
    return ok({"default_password": new_password}, "密码已重置")


@bp.get("/admin-users")
@login_required
def list_admin_users():
    current, error = require_admin()
    if error:
        return error
    query = User.query.filter_by(role="admin").order_by(User.id.desc())
    keyword = request.args.get("keyword")
    status = request.args.get("status")
    if keyword:
        query = query.filter(
            db.or_(
                User.username.like(f"%{keyword}%"),
                User.real_name.like(f"%{keyword}%"),
                User.phone.like(f"%{keyword}%"),
            )
        )
    if status:
        query = query.filter_by(status=status)
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.post("/admin-users")
@login_required
def create_admin_user():
    current, error = require_admin()
    if error:
        return error
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or "123456"
    if not username:
        return fail("请输入管理员账号")
    if len(password) < 6:
        return fail("密码至少6位")
    if User.query.filter_by(username=username).first():
        return fail("账号已存在")
    user = User(
        username=username,
        password=generate_password_hash(password),
        real_name=data.get("real_name") or username,
        role="admin",
        phone=data.get("phone"),
        status=data.get("status", "enabled"),
    )
    db.session.add(user)
    write_operation("create_admin_user", f"新增管理员账号：{username}", operator_id=current.id)
    db.session.commit()
    return ok({"user": user.to_dict(), "default_password": password}, "创建成功")


@bp.put("/admin-users/<int:user_id>")
@login_required
def update_admin_user(user_id):
    current, error = require_admin()
    if error:
        return error
    user = User.query.get_or_404(user_id)
    if user.role != "admin":
        return fail("只能在此页面修改管理员账号")
    data = request.get_json(silent=True) or {}
    for field in ["real_name", "phone", "status"]:
        if field in data:
            setattr(user, field, data[field])
    if "password" in data and data.get("password"):
        if len(data["password"]) < 6:
            return fail("密码至少6位")
        user.password = generate_password_hash(data["password"])
    write_operation("update_admin_user", f"修改管理员账号：{user.username}", operator_id=current.id)
    db.session.commit()
    return ok(user.to_dict(), "更新成功")


@bp.delete("/admin-users/<int:user_id>")
@login_required
def delete_admin_user(user_id):
    current, error = require_admin()
    if error:
        return error
    user = User.query.get_or_404(user_id)
    if user.role != "admin":
        return fail("只能删除管理员账号")
    if user.id == current.id:
        return fail("不能删除当前登录的管理员账号")
    admin_count = User.query.filter_by(role="admin").count()
    if admin_count <= 1:
        return fail("至少保留一个管理员账号")
    username = user.username
    db.session.delete(user)
    write_operation("delete_admin_user", f"删除管理员账号：{username}", operator_id=current.id)
    db.session.commit()
    return ok(message="删除成功")


@bp.get("/registration-fields")
@login_required
def list_registration_fields():
    current, error = require_admin()
    if error:
        return error
    return ok([field.to_dict() for field in registration_field_query().all()])


@bp.post("/registration-fields")
@login_required
def create_registration_field():
    current, error = require_admin()
    if error:
        return error
    data = request.get_json(silent=True) or {}
    field_label = (data.get("field_label") or "").strip()
    field_key = normalize_field_key(data.get("field_key"))
    field_type = data.get("field_type") or "text"
    if not field_label:
        return fail("请输入字段名称")
    if not field_key:
        return fail("字段标识只能使用小写字母、数字和下划线，并以字母开头")
    if field_key in BUILTIN_REGISTRATION_FIELDS:
        return fail("该字段标识为系统内置字段，请换一个")
    if RegistrationField.query.filter_by(field_key=field_key).first():
        return fail("字段标识已存在")
    if field_type not in {"text", "select"}:
        return fail("字段类型不支持")
    field = RegistrationField(
        field_key=field_key,
        field_label=field_label,
        field_type=field_type,
        required=bool(data.get("required")),
        enabled=data.get("enabled", True) is not False,
        builtin=False,
        options=json_dumps(normalize_options(data.get("options"))),
        sort_order=data.get("sort_order") or 100,
    )
    db.session.add(field)
    write_operation("create_registration_field", f"新增注册字段：{field.field_label}", operator_id=current.id)
    db.session.commit()
    return ok(field.to_dict(), "创建成功")


@bp.put("/registration-fields/<int:field_id>")
@login_required
def update_registration_field(field_id):
    current, error = require_admin()
    if error:
        return error
    field = RegistrationField.query.get_or_404(field_id)
    data = request.get_json(silent=True) or {}
    if "field_label" in data:
        field_label = (data.get("field_label") or "").strip()
        if not field_label:
            return fail("请输入字段名称")
        field.field_label = field_label
    if not field.builtin and "field_key" in data:
        field_key = normalize_field_key(data.get("field_key"))
        if not field_key:
            return fail("字段标识只能使用小写字母、数字和下划线，并以字母开头")
        existing = RegistrationField.query.filter(RegistrationField.id != field.id, RegistrationField.field_key == field_key).first()
        if existing:
            return fail("字段标识已存在")
        field.field_key = field_key
    if "field_type" in data:
        field_type = data.get("field_type") or "text"
        if field_type not in {"text", "select"}:
            return fail("字段类型不支持")
        field.field_type = field_type
    if "required" in data:
        field.required = bool(data.get("required"))
    if "enabled" in data:
        field.enabled = bool(data.get("enabled"))
    if "options" in data:
        field.options = json_dumps(normalize_options(data.get("options")))
    if "sort_order" in data:
        field.sort_order = data.get("sort_order") or 0
    write_operation("update_registration_field", f"修改注册字段：{field.field_label}", operator_id=current.id)
    db.session.commit()
    return ok(field.to_dict(), "更新成功")


@bp.delete("/registration-fields/<int:field_id>")
@login_required
def delete_registration_field(field_id):
    current, error = require_admin()
    if error:
        return error
    field = RegistrationField.query.get_or_404(field_id)
    if field.builtin:
        return fail("系统内置字段不能删除，可以关闭显示或改为选填")
    label = field.field_label
    db.session.delete(field)
    write_operation("delete_registration_field", f"删除注册字段：{label}", operator_id=current.id)
    db.session.commit()
    return ok(message="删除成功")


@bp.get("/registration-requests")
@login_required
def list_registration_requests():
    current, error = require_admin()
    if error:
        return error
    query = RegistrationRequest.query.order_by(RegistrationRequest.id.desc())
    keyword = request.args.get("keyword")
    status = request.args.get("status")
    if keyword:
        query = query.filter(
            db.or_(
                RegistrationRequest.student_no.like(f"%{keyword}%"),
                RegistrationRequest.name.like(f"%{keyword}%"),
                RegistrationRequest.phone.like(f"%{keyword}%"),
                RegistrationRequest.college.like(f"%{keyword}%"),
                RegistrationRequest.class_name.like(f"%{keyword}%"),
            )
        )
    if status:
        query = query.filter_by(status=status)
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.post("/registration-requests/<int:request_id>/approve")
@login_required
def approve_registration_request(request_id):
    current, error = require_admin()
    if error:
        return error
    item = RegistrationRequest.query.get_or_404(request_id)
    if item.status != "pending":
        return fail("该申请已审核")
    if User.query.filter_by(username=item.student_no).first():
        return fail("该学号已注册账号，无法重复同意")
    if Person.query.filter_by(student_no=item.student_no).first():
        return fail("该学号已存在人员信息，请先处理重复人员")

    person = Person(
        name=item.name or item.student_no,
        phone=item.phone,
        college=item.college,
        class_name=item.class_name,
        student_no=item.student_no,
        task_types="[]",
        max_task_count=3,
        status="enabled",
    )
    db.session.add(person)
    db.session.flush()
    user = User(
        username=item.student_no,
        password=item.password,
        real_name=person.name,
        role="person",
        phone=person.phone,
        status="enabled",
        person_id=person.id,
    )
    db.session.add(user)
    db.session.flush()
    data = request.get_json(silent=True) or {}
    item.status = "approved"
    item.reviewed_by = current.id
    item.reviewed_at = datetime.utcnow()
    item.review_remark = data.get("review_remark")
    item.person_id = person.id
    item.user_id = user.id
    write_operation("approve_registration_request", f"同意普通人员注册申请：{item.student_no}", operator_id=current.id)
    db.session.commit()
    return ok(item.to_dict(), "已同意申请，账号已开通")


@bp.post("/registration-requests/<int:request_id>/reject")
@login_required
def reject_registration_request(request_id):
    current, error = require_admin()
    if error:
        return error
    item = RegistrationRequest.query.get_or_404(request_id)
    if item.status != "pending":
        return fail("该申请已审核")
    data = request.get_json(silent=True) or {}
    item.status = "rejected"
    item.reviewed_by = current.id
    item.reviewed_at = datetime.utcnow()
    item.review_remark = data.get("review_remark")
    write_operation("reject_registration_request", f"拒绝普通人员注册申请：{item.student_no}", operator_id=current.id)
    db.session.commit()
    return ok(item.to_dict(), "已拒绝申请")
