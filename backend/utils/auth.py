import base64
import hashlib
import hmac
import json
import time
from functools import wraps

from flask import current_app, g, request

from models import User
from utils.response import fail


def _b64encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data):
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _sign(message, secret):
    return _b64encode(hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).digest())


def create_token(user, expires_in=8 * 60 * 60):
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user.id,
        "username": user.username,
        "role": user.role,
        "exp": int(time.time()) + expires_in,
    }
    header_part = _b64encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_part = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    message = f"{header_part}.{payload_part}"
    signature = _sign(message, current_app.config["SECRET_KEY"])
    return f"{message}.{signature}"


def verify_token(token):
    try:
        header_part, payload_part, signature = token.split(".")
        message = f"{header_part}.{payload_part}"
        expected = _sign(message, current_app.config["SECRET_KEY"])
        if not hmac.compare_digest(signature, expected):
            return None, "token签名无效"
        payload = json.loads(_b64decode(payload_part))
        if payload.get("exp", 0) < int(time.time()):
            return None, "登录已过期"
        user = User.query.get(payload.get("sub"))
        if not user or user.status != "enabled":
            return None, "用户不可用"
        return user, None
    except Exception:
        return None, "token无效"


def get_current_user():
    auth_header = request.headers.get("Authorization", "")
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    if not token:
        legacy_user_id = request.headers.get("X-User-Id")
        return User.query.get(legacy_user_id) if legacy_user_id else None
    user, _ = verify_token(token)
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return fail("请先登录", 401)
        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            return fail("请先登录", 401)
        if user.role != "admin":
            return fail("无权限操作", 403)
        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper
