from pathlib import Path

from flask import Blueprint, current_app, request

from config import BASE_DIR
from services.ai_service import ai_configured, chat_json
from services.log_service import write_operation
from extensions import db
from utils.auth import get_current_user, login_required
from utils.response import fail, ok


bp = Blueprint("ai", __name__, url_prefix="/api")


def require_admin():
    current = get_current_user()
    if not current or current.role != "admin":
        return None, fail("无权限操作", 403)
    return current, None


def masked_key(value):
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}****{value[-4:]}"


def ai_status_payload():
    key = current_app.config.get("AI_API_KEY", "")
    return {
        "configured": ai_configured(),
        "api_base": current_app.config.get("AI_API_BASE", ""),
        "model": current_app.config.get("AI_MODEL", ""),
        "ocr_model": current_app.config.get("AI_OCR_MODEL", ""),
        "timeout_seconds": current_app.config.get("AI_TIMEOUT_SECONDS", 60),
        "api_key_masked": masked_key(key),
    }


def update_env(values):
    env_path = Path(BASE_DIR) / ".env"
    existing = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if not line or line.lstrip().startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            existing[key] = value
    existing.update({key: str(value) for key, value in values.items()})
    ordered_keys = [
        "FLASK_ENV",
        "SECRET_KEY",
        "DATABASE_URL",
        "UPLOAD_FOLDER",
        "JWT_EXPIRES_HOURS",
        "AI_API_KEY",
        "AI_API_BASE",
        "AI_MODEL",
        "AI_OCR_MODEL",
        "AI_TIMEOUT_SECONDS",
    ]
    lines = []
    for key in ordered_keys:
        if key in existing:
            lines.append(f"{key}={existing[key]}")
    for key in sorted(existing):
        if key not in ordered_keys:
            lines.append(f"{key}={existing[key]}")
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@bp.get("/ai/status")
@login_required
def ai_status():
    current, error = require_admin()
    if error:
        return error
    return ok(ai_status_payload())


@bp.put("/ai/config")
@login_required
def update_ai_config():
    current, error = require_admin()
    if error:
        return error
    data = request.get_json(silent=True) or {}
    api_key = data.get("api_key")
    api_base = (data.get("api_base") or current_app.config.get("AI_API_BASE") or "").strip()
    model = (data.get("model") or current_app.config.get("AI_MODEL") or "").strip()
    ocr_model = (data.get("ocr_model") or model).strip()
    timeout_seconds = int(data.get("timeout_seconds") or current_app.config.get("AI_TIMEOUT_SECONDS", 60))

    if not api_base:
        return fail("请输入 AI API Base")
    if not model:
        return fail("请输入 AI 排班模型")
    if timeout_seconds < 5:
        return fail("超时时间不能小于 5 秒")

    if api_key is not None:
        current_app.config["AI_API_KEY"] = api_key.strip()
    current_app.config["AI_API_BASE"] = api_base.rstrip("/")
    current_app.config["AI_MODEL"] = model
    current_app.config["AI_OCR_MODEL"] = ocr_model
    current_app.config["AI_TIMEOUT_SECONDS"] = timeout_seconds

    values = {
        "AI_API_BASE": current_app.config["AI_API_BASE"],
        "AI_MODEL": current_app.config["AI_MODEL"],
        "AI_OCR_MODEL": current_app.config["AI_OCR_MODEL"],
        "AI_TIMEOUT_SECONDS": current_app.config["AI_TIMEOUT_SECONDS"],
    }
    if api_key is not None:
        values["AI_API_KEY"] = current_app.config["AI_API_KEY"]
    update_env(values)

    write_operation("update_ai_config", "更新AI配置", operator_id=current.id)
    db.session.commit()
    return ok(ai_status_payload(), "保存成功")


@bp.post("/ai/test")
@login_required
def test_ai_config():
    current, error = require_admin()
    if error:
        return error
    if not ai_configured():
        return fail("AI API Key 未配置")
    try:
        result = chat_json([
            {"role": "system", "content": "你是系统连通性测试助手，只返回 JSON。"},
            {"role": "user", "content": "{\"ok\":true,\"message\":\"AI连接成功\"}"},
        ])
    except Exception as exc:
        return fail(f"AI连接失败：{exc}")
    write_operation("test_ai_config", "测试AI连接", operator_id=current.id)
    db.session.commit()
    return ok({"result": result or {}, "status": ai_status_payload()}, "AI连接成功")
