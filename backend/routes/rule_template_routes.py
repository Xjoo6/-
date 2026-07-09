from flask import Blueprint, g, request

from extensions import db
from models import ScheduleRuleTemplate
from services.log_service import write_operation
from utils.model import json_dumps
from utils.response import ok, page_result


bp = Blueprint("rule_templates", __name__, url_prefix="/api/schedule-rule-templates")


@bp.get("")
def list_rule_templates():
    query = ScheduleRuleTemplate.query.order_by(ScheduleRuleTemplate.id.desc())
    keyword = request.args.get("keyword")
    if keyword:
        query = query.filter(ScheduleRuleTemplate.rule_name.like(f"%{keyword}%"))
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 50))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.post("")
def create_rule_template():
    data = request.get_json(silent=True) or {}
    current_user = getattr(g, "current_user", None)
    template = ScheduleRuleTemplate(
        rule_name=data.get("rule_name"),
        description=data.get("description"),
        rule_config=json_dumps(data.get("rule_config", {})),
        status=data.get("status", "enabled"),
        created_by=current_user.id if current_user else None,
    )
    db.session.add(template)
    write_operation("create_schedule_rule_template", f"新增排班规则模板：{template.rule_name}", getattr(current_user, "id", None))
    db.session.commit()
    return ok(template.to_dict(), "创建成功")


@bp.put("/<int:template_id>")
def update_rule_template(template_id):
    template = ScheduleRuleTemplate.query.get_or_404(template_id)
    data = request.get_json(silent=True) or {}
    for field in ["rule_name", "description", "status"]:
        if field in data:
            setattr(template, field, data[field])
    if "rule_config" in data:
        template.rule_config = json_dumps(data["rule_config"])
    current_user = getattr(g, "current_user", None)
    write_operation("update_schedule_rule_template", f"修改排班规则模板：{template.rule_name}", getattr(current_user, "id", None))
    db.session.commit()
    return ok(template.to_dict(), "更新成功")


@bp.delete("/<int:template_id>")
def delete_rule_template(template_id):
    template = ScheduleRuleTemplate.query.get_or_404(template_id)
    current_user = getattr(g, "current_user", None)
    db.session.delete(template)
    write_operation("delete_schedule_rule_template", f"删除排班规则模板：{template.rule_name}", getattr(current_user, "id", None))
    db.session.commit()
    return ok(message="删除成功")
