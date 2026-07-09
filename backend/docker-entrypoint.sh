#!/bin/sh
set -e

echo "Waiting for database..."
python - <<'PY'
import time
from app import app
from extensions import db

last_error = None
for _ in range(60):
    try:
        with app.app_context():
            conn = db.engine.connect()
            conn.close()
        print("Database is ready.")
        break
    except Exception as exc:
        last_error = exc
        time.sleep(2)
else:
    raise SystemExit(f"Database is not ready: {last_error}")
PY

flask --app app init-db

exec gunicorn -w "${GUNICORN_WORKERS:-2}" -b 0.0.0.0:5000 app:app
