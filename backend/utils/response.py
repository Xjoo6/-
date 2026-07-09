def ok(data=None, message="success"):
    return {"code": 0, "message": message, "data": data}


def fail(message="error", code=400, data=None):
    return {"code": code, "message": message, "data": data}, code


def page_result(items, total, page, page_size):
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
