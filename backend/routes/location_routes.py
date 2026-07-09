import json

from flask import Blueprint, request

from extensions import db
from models import AbnormalRecord, CheckLocation, InspectionAssignment, InspectionResult, ScheduleResult
from services.export_service import pick, read_excel_rows, send_export_file, write_workbook
from services.ai_service import ai_configured, chat_json
from services.log_service import write_operation, write_sync
from utils.response import fail, ok, page_result


bp = Blueprint("locations", __name__, url_prefix="/api")


def infer_floor(location_name):
    text = str(location_name or "").strip()
    digits = "".join(ch for ch in text if ch.isdigit())
    if len(digits) >= 4:
        return digits[1]
    if len(digits) >= 3:
        return digits[0]
    return None


def normalize_status(value):
    text = str(value or "").strip().lower()
    if text in {"disabled", "停用", "否", "不可用", "0", "false"}:
        return "disabled"
    return "enabled"


def chinese_building_name(value):
    text = str(value or "").strip()
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        return text
    names = {
        "1": "一教",
        "2": "二教",
        "3": "三教",
        "4": "四教",
        "5": "五教",
        "6": "六教",
        "7": "七教",
        "8": "八教",
        "9": "九教",
    }
    return names.get(digits[0], f"{digits[0]}教")


def candidate_location_code(row):
    direct = pick(row, "地点名称", "地点", "教室号", "教室", "房间号", "location_name")
    if direct:
        return direct
    for key, value in row.items():
        if value in (None, ""):
            continue
        text = str(value).strip()
        digits = "".join(ch for ch in text if ch.isdigit())
        key_text = str(key)
        if len(digits) >= 3 and "序号" not in key_text:
            return text
    return None


def prompt_mentions(prompt, *keywords):
    return all(keyword in prompt for keyword in keywords)


def parse_locations_by_prompt(rows, prompt):
    records = []
    use_first_digit_building = prompt_mentions(prompt, "第一位", "教学楼") or prompt_mentions(prompt, "第一位", "楼号")
    use_second_digit_floor = prompt_mentions(prompt, "第二位", "楼层")

    for row in rows:
        location_name = candidate_location_code(row)
        if not location_name:
            continue
        digits = "".join(ch for ch in str(location_name) if ch.isdigit())
        building = pick(row, "所属教学楼", "教学楼", "楼栋", "教学楼名称", "building")
        floor = pick(row, "楼层", "所在楼层", "floor")
        if use_first_digit_building and digits:
            building = chinese_building_name(digits[0])
        if use_second_digit_floor and len(digits) >= 2:
            floor = digits[1]
        records.append({
            "location_name": str(location_name).strip(),
            "building": building or chinese_building_name(location_name),
            "floor": floor or infer_floor(location_name),
            "location_type": pick(row, "地点类型", "类型", "location_type", default="教室"),
            "status": normalize_status(pick(row, "状态", "是否启用", "status", default="enabled")),
            "remark": pick(row, "备注", "remark") or "按导入提示词解析",
        })

    return records


def compact_rows(rows, limit=60):
    compacted = []
    for row in rows[:limit]:
        compacted.append({str(key): value for key, value in row.items() if value not in (None, "")})
    return compacted


def location_exists_key(location_name, building):
    return str(location_name or "").strip(), str(building or "").strip()


def save_location_records(records):
    imported = 0
    skipped = 0
    failed = 0
    existing = {
        location_exists_key(item.location_name, item.building)
        for item in CheckLocation.query.all()
    }

    for item in records:
        location_name = item.get("location_name") or item.get("地点名称") or item.get("教室号")
        if not location_name:
            failed += 1
            continue
        building = item.get("building") or item.get("所属教学楼") or item.get("教学楼")
        key = location_exists_key(location_name, building)
        if key in existing:
            skipped += 1
            continue
        existing.add(key)
        db.session.add(CheckLocation(
            location_name=str(location_name).strip(),
            building=str(building).strip() if building else None,
            floor=item.get("floor") or item.get("楼层") or infer_floor(location_name),
            location_type=item.get("location_type") or item.get("地点类型") or "教室",
            status=normalize_status(item.get("status") or item.get("状态") or "enabled"),
            remark=item.get("remark") or item.get("备注"),
        ))
        imported += 1

    return imported, skipped, failed


def cleanup_location_refs(location_ids):
    ScheduleResult.query.filter(ScheduleResult.location_id.in_(location_ids)).update(
        {"location_id": None},
        synchronize_session=False,
    )
    AbnormalRecord.query.filter(AbnormalRecord.location_id.in_(location_ids)).update(
        {"location_id": None},
        synchronize_session=False,
    )
    InspectionResult.query.filter(InspectionResult.location_id.in_(location_ids)).delete(synchronize_session=False)
    InspectionAssignment.query.filter(InspectionAssignment.location_id.in_(location_ids)).delete(synchronize_session=False)


def paginate(query):
    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 20))
    pagination = query.paginate(page=page, per_page=page_size, error_out=False)
    return ok(page_result([item.to_dict() for item in pagination.items], pagination.total, page, page_size))


@bp.get("/locations")
def list_locations():
    query = CheckLocation.query.order_by(CheckLocation.building, CheckLocation.floor, CheckLocation.location_name)
    for field in ["building", "floor", "location_type", "status"]:
        value = request.args.get(field)
        if value:
            query = query.filter(getattr(CheckLocation, field) == value)
    keyword = request.args.get("keyword")
    if keyword:
        query = query.filter(CheckLocation.location_name.like(f"%{keyword}%"))
    return paginate(query)


@bp.post("/locations")
def create_location():
    data = request.get_json(silent=True) or {}
    location = CheckLocation(
        location_name=data.get("location_name"),
        building=data.get("building"),
        floor=data.get("floor"),
        location_type=data.get("location_type"),
        status=data.get("status", "enabled"),
        remark=data.get("remark"),
    )
    db.session.add(location)
    write_operation("create_location", f"新增地点：{location.location_name}")
    db.session.commit()
    return ok(location.to_dict(), "创建成功")


@bp.put("/locations/<int:location_id>")
def update_location(location_id):
    location = CheckLocation.query.get_or_404(location_id)
    data = request.get_json(silent=True) or {}
    for field in ["location_name", "building", "floor", "location_type", "status", "remark"]:
        if field in data:
            setattr(location, field, data[field])
    write_sync("location", "check_location", "inspection", "update")
    write_operation("update_location", f"修改地点：{location.location_name}")
    db.session.commit()
    return ok(location.to_dict(), "更新成功")


@bp.delete("/locations/<int:location_id>")
def delete_location(location_id):
    location = CheckLocation.query.get_or_404(location_id)
    cleanup_location_refs([location_id])
    db.session.delete(location)
    write_operation("delete_location", f"删除地点：{location.location_name}")
    db.session.commit()
    return ok(message="删除成功")


@bp.post("/locations/batch-delete")
def batch_delete_locations():
    data = request.get_json(silent=True) or {}
    ids = [int(item) for item in data.get("ids", []) if item]
    if not ids:
        return fail("请选择要删除的数据")
    cleanup_location_refs(ids)
    deleted = CheckLocation.query.filter(CheckLocation.id.in_(ids)).delete(synchronize_session=False)
    write_operation("batch_delete_locations", f"批量删除地点 {deleted} 条")
    db.session.commit()
    return ok({"deleted": deleted}, "批量删除成功")


@bp.post("/locations/import")
def import_locations():
    file = request.files.get("file")
    if not file:
        return fail("请上传 Excel 文件")
    rows = read_excel_rows(file)
    records = []
    for row in rows:
        location_name = pick(row, "地点名称", "地点", "教室号", "教室", "房间号", "location_name")
        if not location_name:
            continue
        building = pick(row, "所属教学楼", "教学楼", "楼栋", "教学楼名称", "building")
        records.append({
            "location_name": str(location_name).strip(),
            "building": building,
            "floor": pick(row, "楼层", "所在楼层", "floor") or infer_floor(location_name),
            "location_type": pick(row, "地点类型", "类型", "location_type", default="教室"),
            "status": normalize_status(pick(row, "状态", "是否启用", "status", default="enabled")),
            "remark": pick(row, "备注", "remark"),
        })
    imported, skipped, failed = save_location_records(records)
    write_operation("import_locations", f"导入地点 {imported} 条，跳过 {skipped} 条")
    db.session.commit()
    return ok({"imported": imported, "skipped": skipped, "failed": failed}, "导入成功")


@bp.post("/locations/import-ai")
def import_locations_ai():
    file = request.files.get("file")
    prompt = (request.form.get("prompt") or "").strip()
    if not file:
        return fail("请上传 Excel 文件")
    if not ai_configured():
        return fail("AI未配置，不能使用AI导入。请先到系统管理 -> AI配置填写可用模型。")

    rows = read_excel_rows(file)
    if not rows:
        return fail("Excel中没有识别到可导入的数据")

    rule_records = parse_locations_by_prompt(rows, prompt)
    if rule_records and len(rule_records) >= max(1, int(len(rows) * 0.6)):
        imported, skipped, failed = save_location_records(rule_records)
        write_operation("import_locations_ai", f"提示词规则导入地点 {imported} 条，跳过 {skipped} 条，失败 {failed} 条")
        db.session.commit()
        return ok({
            "imported": imported,
            "skipped": skipped,
            "failed": failed,
            "recognized": len(rule_records),
            "ai_used": False,
            "message": "已根据导入提示词在本地完成解析，未等待AI接口。",
        }, "提示词规则导入成功")

    sample_rows = compact_rows(rows, limit=60)
    messages = [
        {
            "role": "system",
            "content": (
                "你是校园系统 Excel 导入助手。请把用户提供的检查地点 Excel 行数据转换成统一 JSON。"
                "必须只返回 JSON 对象，格式为 {\"records\":[...]}。"
                "每个 record 包含 location_name, building, floor, location_type, status, remark。"
                "location_name 是教室号/地点名称；building 是教学楼，例如二教、三教；floor 是楼层；"
                "location_type 默认教室；status 默认 enabled。"
                "如果用户提示了编码规则，必须按提示解析。例如：3208 第一位是教学楼号，第二位是楼层，最后两位是教室编号，"
                "则 3208 应解析为 building=三教, floor=2, location_name=3208。"
                "无法确定的字段留空字符串，不要编造不存在的地点。"
                "如果数据行很多，只需要根据提供的样本判断字段含义并转换样本中的所有行。"
            ),
        },
        {
            "role": "user",
            "content": json.dumps({
                "admin_prompt": prompt,
                "rows": sample_rows,
                "expected_schema": ["location_name", "building", "floor", "location_type", "status", "remark"],
            }, ensure_ascii=False, default=str),
        },
    ]
    try:
        ai_result = chat_json(messages)
    except Exception as exc:
        if rule_records:
            imported, skipped, failed = save_location_records(rule_records)
            write_operation("import_locations_ai_fallback", f"AI超时后按提示词规则导入地点 {imported} 条，跳过 {skipped} 条，失败 {failed} 条")
            db.session.commit()
            return ok({
                "imported": imported,
                "skipped": skipped,
                "failed": failed,
                "recognized": len(rule_records),
                "ai_used": False,
                "ai_error": str(exc),
                "message": "AI接口超时，已改用导入提示词规则解析。",
            }, "已使用提示词规则导入")
        return fail(f"AI导入识别失败：{exc}。建议减少Excel行数，或在提示词里写清楚编码规则，例如“3208第一位是教学楼号，第二位是楼层”。")

    records = ai_result.get("records") if isinstance(ai_result, dict) else None
    if not isinstance(records, list) or not records:
        return fail("AI没有识别到可导入的地点数据，请补充导入提示词或检查Excel内容")

    normalized = []
    for item in records:
        if not isinstance(item, dict):
            continue
        location_name = item.get("location_name") or item.get("地点名称") or item.get("教室号")
        building = item.get("building") or item.get("所属教学楼") or item.get("教学楼")
        if not building and location_name:
            building = chinese_building_name(location_name)
        normalized.append({
            "location_name": str(location_name).strip() if location_name else "",
            "building": str(building).strip() if building else "",
            "floor": item.get("floor") or infer_floor(location_name),
            "location_type": item.get("location_type") or "教室",
            "status": normalize_status(item.get("status") or "enabled"),
            "remark": item.get("remark"),
        })

    imported, skipped, failed = save_location_records(normalized)
    write_operation("import_locations_ai", f"AI导入地点 {imported} 条，跳过 {skipped} 条，失败 {failed} 条")
    db.session.commit()
    return ok({
        "imported": imported,
        "skipped": skipped,
        "failed": failed,
        "recognized": len(normalized),
        "ai_result": ai_result,
    }, "AI导入成功")


@bp.get("/locations/export")
def export_locations():
    locations = CheckLocation.query.order_by(CheckLocation.building, CheckLocation.floor, CheckLocation.location_name).all()
    headers = ["地点名称", "所属教学楼", "楼层", "地点类型", "状态", "备注"]
    rows = [
        [item.location_name, item.building, item.floor, item.location_type, item.status, item.remark]
        for item in locations
    ]
    path = write_workbook("检查地点", headers, rows, "locations")
    write_operation("export_locations", "导出地点列表")
    db.session.commit()
    return send_export_file(path, "locations.xlsx")
