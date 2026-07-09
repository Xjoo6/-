from flask import Blueprint, request
from werkzeug.security import generate_password_hash

from extensions import db
from models import (
    AbnormalRecord,
    ClassSchedule,
    GroupMember,
    InspectionAssignment,
    InspectionResult,
    Person,
    PersonCategory,
    ScheduleResult,
    ScheduleUploadRecord,
    User,
    WorkGroup,
)
from services.export_service import pick, read_excel_rows, send_export_file, write_workbook
from services.log_service import write_operation, write_sync
from utils.model import json_dumps
from utils.response import fail, ok, page_result


bp = Blueprint("persons", __name__, url_prefix="/api")


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.get("/person-categories")
def list_categories():
    query = PersonCategory.query.order_by(PersonCategory.id.desc())
    keyword = request.args.get("keyword")
    if keyword:
        query = query.filter(PersonCategory.category_name.like(f"%{keyword}%"))
    return paginate(query)


@bp.post("/person-categories")
def create_category():
    data = request.get_json(silent=True) or {}
    category = PersonCategory(
        category_name=data.get("category_name"),
        description=data.get("description"),
        status=data.get("status", "enabled"),
    )
    db.session.add(category)
    write_operation("create_person_category", f"新增人员类别：{category.category_name}")
    db.session.commit()
    return ok(category.to_dict(), "创建成功")


@bp.put("/person-categories/<int:category_id>")
def update_category(category_id):
    category = PersonCategory.query.get_or_404(category_id)
    data = request.get_json(silent=True) or {}
    for field in ["category_name", "description", "status"]:
        if field in data:
            setattr(category, field, data[field])
    write_sync("person_category", "person_category", "schedule", "update")
    write_operation("update_person_category", f"修改人员类别：{category.category_name}")
    db.session.commit()
    return ok(category.to_dict(), "更新成功")


@bp.delete("/person-categories/<int:category_id>")
def delete_category(category_id):
    category = PersonCategory.query.get_or_404(category_id)
    Person.query.filter_by(category_id=category_id).update({"category_id": None})
    WorkGroup.query.filter_by(category_id=category_id).update({"category_id": None})
    db.session.delete(category)
    write_operation("delete_person_category", f"删除人员类别：{category.category_name}")
    db.session.commit()
    return ok(message="删除成功")


@bp.post("/person-categories/batch-delete")
def batch_delete_categories():
    data = request.get_json(silent=True) or {}
    ids = [int(item) for item in data.get("ids", []) if item]
    if not ids:
        return fail("请选择要删除的数据")
    Person.query.filter(Person.category_id.in_(ids)).update({"category_id": None}, synchronize_session=False)
    WorkGroup.query.filter(WorkGroup.category_id.in_(ids)).update({"category_id": None}, synchronize_session=False)
    deleted = PersonCategory.query.filter(PersonCategory.id.in_(ids)).delete(synchronize_session=False)
    write_operation("batch_delete_person_categories", f"批量删除人员类别 {deleted} 条")
    db.session.commit()
    return ok({"deleted": deleted}, "批量删除成功")


@bp.get("/person-categories/<int:category_id>/stats")
def category_stats(category_id):
    person_count = Person.query.filter_by(category_id=category_id).count()
    task_count = (
        ScheduleResult.query.join(Person, ScheduleResult.person_id == Person.id)
        .filter(Person.category_id == category_id)
        .count()
    )
    return ok({"person_count": person_count, "task_count": task_count})


@bp.get("/persons")
def list_persons():
    query = Person.query.order_by(Person.id.desc())
    keyword = request.args.get("keyword")
    category_id = request.args.get("category_id")
    college = request.args.get("college")
    class_name = request.args.get("class_name")
    task_type = request.args.get("task_type")

    if keyword:
        query = query.filter(Person.name.like(f"%{keyword}%"))
    if category_id:
        query = query.filter_by(category_id=category_id)
    if college:
        query = query.filter(Person.college.like(f"%{college}%"))
    if class_name:
        query = query.filter(Person.class_name.like(f"%{class_name}%"))
    if task_type:
        query = query.filter(Person.task_types.like(f"%{task_type}%"))
    return paginate(query)


@bp.post("/persons")
def create_person():
    data = request.get_json(silent=True) or {}
    student_no = (data.get("student_no") or "").strip()
    if student_no and Person.query.filter_by(student_no=student_no).first():
        return fail("学号已存在")
    person = Person(
        name=data.get("name"),
        phone=data.get("phone"),
        college=data.get("college"),
        class_name=data.get("class_name"),
        student_no=student_no or None,
        category_id=data.get("category_id"),
        task_types=json_dumps(data.get("task_types", [])),
        max_task_count=data.get("max_task_count", 3),
        status=data.get("status", "enabled"),
        remark=data.get("remark"),
    )
    db.session.add(person)
    write_operation("create_person", f"新增人员：{person.name}")
    db.session.commit()
    return ok(person.to_dict(), "创建成功")


@bp.put("/persons/<int:person_id>")
def update_person(person_id):
    person = Person.query.get_or_404(person_id)
    data = request.get_json(silent=True) or {}
    new_student_no = (data.get("student_no") or "").strip() if "student_no" in data else None
    user = User.query.filter_by(person_id=person.id, role="person").first()
    if user and "student_no" in data and not new_student_no:
        return fail("已开通账号的人员不能清空学号")
    if new_student_no and new_student_no != person.student_no:
        if Person.query.filter(Person.id != person.id, Person.student_no == new_student_no).first():
            return fail("学号已存在")
        if User.query.filter(User.person_id != person.id, User.username == new_student_no).first():
            return fail("该学号账号已存在")
    if "student_no" in data:
        data["student_no"] = new_student_no or None
    for field in [
        "name",
        "phone",
        "college",
        "class_name",
        "student_no",
        "category_id",
        "max_task_count",
        "status",
        "remark",
    ]:
        if field in data:
            setattr(person, field, data[field])
    if "task_types" in data:
        person.task_types = json_dumps(data["task_types"])
    if user:
        if new_student_no:
            user.username = new_student_no
        if "name" in data:
            user.real_name = person.name
        if "phone" in data:
            user.phone = person.phone
    write_sync("person", "person", "schedule", "update")
    write_operation("update_person", f"修改人员：{person.name}")
    db.session.commit()
    return ok(person.to_dict(), "更新成功")


@bp.delete("/persons/<int:person_id>")
def delete_person(person_id):
    person = Person.query.get_or_404(person_id)
    delete_person_related(person_id)
    db.session.delete(person)
    write_operation("delete_person", f"删除人员：{person.name}")
    db.session.commit()
    return ok(message="删除成功")


def delete_person_related(person_id):
    User.query.filter_by(person_id=person_id).delete()
    GroupMember.query.filter_by(person_id=person_id).delete()
    ClassSchedule.query.filter_by(person_id=person_id).delete()
    ScheduleUploadRecord.query.filter_by(person_id=person_id).delete()
    InspectionAssignment.query.filter_by(person_id=person_id).delete()
    InspectionResult.query.filter_by(person_id=person_id).delete()
    WorkGroup.query.filter_by(leader_id=person_id).update({"leader_id": None})
    ScheduleResult.query.filter_by(person_id=person_id).update({"person_id": None})
    AbnormalRecord.query.filter_by(person_id=person_id).update({"person_id": None})


@bp.post("/persons/batch-delete")
def batch_delete_persons():
    data = request.get_json(silent=True) or {}
    ids = [int(item) for item in data.get("ids", []) if item]
    if not ids:
        return fail("请选择要删除的数据")
    persons = Person.query.filter(Person.id.in_(ids)).all()
    for person in persons:
        delete_person_related(person.id)
        db.session.delete(person)
    write_operation("batch_delete_persons", f"批量删除人员 {len(persons)} 条")
    db.session.commit()
    return ok({"deleted": len(persons)}, "批量删除成功")


@bp.post("/persons/import")
def import_persons():
    file = request.files.get("file")
    if not file:
        return fail("请上传 Excel 文件")
    rows = read_excel_rows(file)
    imported = 0
    categories = {item.category_name: item for item in PersonCategory.query.all()}

    for row in rows:
        name = pick(row, "姓名", "name")
        if not name:
            continue
        category_id = pick(row, "人员类别ID", "category_id")
        category_name = pick(row, "人员类别", "category_name")
        if not category_id and category_name:
            category = categories.get(str(category_name))
            if not category:
                category = PersonCategory(category_name=str(category_name), status="enabled")
                db.session.add(category)
                db.session.flush()
                categories[category.category_name] = category
            category_id = category.id
        task_types = pick(row, "可参与任务类型", "task_types", default="")
        if isinstance(task_types, str):
            task_types = [item.strip() for item in task_types.replace("，", ",").split(",") if item.strip()]
        person = Person(
            name=str(name),
            phone=pick(row, "手机号", "phone"),
            college=pick(row, "学院", "college"),
            class_name=pick(row, "班级", "class_name"),
            student_no=pick(row, "学号", "student_no"),
            category_id=category_id,
            task_types=json_dumps(task_types or []),
            max_task_count=int(pick(row, "最大任务次数", "max_task_count", default=3) or 3),
            status=pick(row, "是否可用", "状态", "status", default="enabled"),
            remark=pick(row, "备注", "remark"),
        )
        db.session.add(person)
        imported += 1

    write_operation("import_persons", f"导入人员 {imported} 条")
    db.session.commit()
    return ok({"imported": imported}, "导入成功")


@bp.get("/persons/export")
def export_persons():
    persons = Person.query.order_by(Person.id.asc()).all()
    headers = ["姓名", "手机号", "学院", "班级", "学号", "人员类别", "可参与任务类型", "最大任务次数", "状态", "备注"]
    rows = []
    for person in persons:
        rows.append([
            person.name,
            person.phone,
            person.college,
            person.class_name,
            person.student_no,
            person.category.category_name if person.category else "",
            "、".join(person.to_dict().get("task_types") or []),
            person.max_task_count,
            person.status,
            person.remark,
        ])
    path = write_workbook("人员信息", headers, rows, "persons")
    write_operation("export_persons", "导出人员信息")
    db.session.commit()
    return send_export_file(path, "persons.xlsx")


@bp.get("/persons/<int:person_id>/groups")
def person_groups(person_id):
    members = GroupMember.query.filter_by(person_id=person_id).all()
    return ok([member.to_dict() for member in members])


@bp.post("/persons/<int:person_id>/create-user")
def create_person_user(person_id):
    person = Person.query.get_or_404(person_id)
    existing = User.query.filter_by(person_id=person.id).first()
    if existing:
        return ok({"user": existing.to_dict(), "default_password": None, "created": False}, "该人员已开通账号")
    data = request.get_json(silent=True) or {}
    username = data.get("username") or person.student_no or person.phone
    if not username:
        return fail("该人员没有学号或手机号，请手动提供 username")
    if User.query.filter_by(username=username).first():
        return fail("账号已存在，请换一个 username")
    user = User(
        username=username,
        password=generate_password_hash(data.get("password") or "123456"),
        real_name=person.name,
        role="person",
        phone=person.phone,
        status="enabled",
        person_id=person.id,
    )
    db.session.add(user)
    write_operation("create_person_user", f"为人员 {person.name} 开通账号：{username}")
    db.session.commit()
    return ok({"user": user.to_dict(), "default_password": "123456", "created": True}, "开通成功")
