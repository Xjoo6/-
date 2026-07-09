import json
from datetime import date, datetime, time


def serialize_value(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    return value


def to_dict(instance, extra=None):
    data = {
        column.name: serialize_value(getattr(instance, column.name))
        for column in instance.__table__.columns
    }
    if extra:
        data.update(extra)
    return data


def json_dumps(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False)


def json_loads(value, default=None):
    if not value:
        return default if default is not None else []
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except ValueError:
        return default if default is not None else []
