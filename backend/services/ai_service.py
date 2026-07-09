import base64
import json
import mimetypes
import re
from pathlib import Path

import requests
from flask import current_app


def ai_configured():
    return bool(current_app.config.get("AI_API_KEY"))


def _json_from_text(text):
    if not text:
        return None
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.S)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start:end + 1])
        start = cleaned.find("[")
        end = cleaned.rfind("]")
        if start >= 0 and end > start:
            return json.loads(cleaned[start:end + 1])
    return None


def chat_json(messages, model=None):
    if not ai_configured():
        return None

    base = current_app.config.get("AI_API_BASE", "").rstrip("/")
    url = f"{base}/chat/completions"
    headers = {
        "Authorization": f"Bearer {current_app.config['AI_API_KEY']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model or current_app.config.get("AI_MODEL"),
        "messages": messages,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    response = requests.post(
        url,
        headers=headers,
        json=payload,
        timeout=current_app.config.get("AI_TIMEOUT_SECONDS", 60),
    )
    response.raise_for_status()
    data = response.json()
    content = data["choices"][0]["message"]["content"]
    return _json_from_text(content)


def image_data_url(path):
    file_path = Path(path)
    mime = mimetypes.guess_type(file_path.name)[0] or "image/png"
    encoded = base64.b64encode(file_path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def recognize_class_schedule_image(image_path, semester=None, week_no=None):
    messages = [
        {
            "role": "system",
            "content": (
                "你是校园课表截图识别助手，专门识别手机课表截图中的有课时间。"
                "图片通常是周课表：顶部是周一到周日，左侧是第1到第13节及时间，"
                "中间彩色课程块表示有课。请根据课程块所在列识别星期，根据课程块上下边界识别开始节次和结束节次。"
                "必须只返回 JSON 对象，格式为 {\"items\":[...]}。"
                "每个 item 包含 semester, week_no, weekday, start_section, end_section, start_time, end_time,"
                " course_name, classroom, teacher。weekday 用 1-7 表示周一到周日；节次必须是数字。"
                "只输出图片中真实存在彩色课程块的时间段；如果某一天整列没有课程块，items 中不要出现这一天。"
                "如果一个课程块跨多节，例如覆盖第1到第4节，就输出 start_section=1,end_section=4。"
                "如果顶部能识别到“第20周”这类文字，week_no 输出 20；否则使用用户提供的默认周次。"
                "课程文字通常包含教室、课程名、教师，请尽量拆分；无法确认的字段用空字符串。"
                "不要输出空白时间段，不要把无课程的空白列、提示文字、按钮、背景图片识别为课程。"
            ),
        },
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        f"请识别这张课表截图中所有有课的时间段。默认学期：{semester or ''}，默认周次：{week_no or ''}。"
                        "重点识别橙色/红色课程块：周几、第几节到第几节、课程名称、教室、教师。"
                        "没有课程块的星期不要输出，例如周三没课就不要返回 weekday=3 的任何 item。"
                        "示例输出：{\"items\":[{\"semester\":\"2025-2026-2\",\"week_no\":20,\"weekday\":1,"
                        "\"start_section\":1,\"end_section\":4,\"start_time\":\"08:30\",\"end_time\":\"12:00\","
                        "\"course_name\":\"Java程序设计实训\",\"classroom\":\"3116智慧教室\",\"teacher\":\"李崇\"}]}"
                    ),
                },
                {"type": "image_url", "image_url": {"url": image_data_url(image_path)}},
            ],
        },
    ]
    result = chat_json(messages, model=current_app.config.get("AI_OCR_MODEL"))
    if not result:
        return None
    items = result.get("items") if isinstance(result, dict) else result
    if not isinstance(items, list):
        return None
    normalized = []
    for item in items:
        if not isinstance(item, dict):
            continue
        weekday = _to_int(item.get("weekday"))
        start_section = _to_int(item.get("start_section"))
        end_section = _to_int(item.get("end_section"))
        if not weekday or not start_section or not end_section:
            continue
        if weekday < 1 or weekday > 7:
            continue
        if end_section < start_section:
            start_section, end_section = end_section, start_section
        course_name = _clean_text(item.get("course_name"))
        classroom = _clean_text(item.get("classroom"))
        teacher = _clean_text(item.get("teacher"))
        if not any([course_name, classroom, teacher]):
            continue
        normalized.append({
            "semester": item.get("semester") or semester,
            "week_no": _to_int(item.get("week_no")) or week_no,
            "weekday": weekday,
            "start_section": start_section,
            "end_section": end_section,
            "start_time": _clean_text(item.get("start_time")),
            "end_time": _clean_text(item.get("end_time")),
            "course_name": course_name,
            "classroom": classroom,
            "teacher": teacher,
        })
    return sorted(normalized, key=_schedule_sort_key)


def _to_int(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        match = re.search(r"\d+", str(value))
        return int(match.group(0)) if match else None


def _clean_text(value):
    if value in (None, ""):
        return ""
    return str(value).strip()


def _schedule_sort_key(item):
    return (
        _to_int(item.get("weekday")) or 99,
        _to_int(item.get("start_section")) or 99,
        _to_int(item.get("end_section")) or 99,
        item.get("course_name") or "",
    )
