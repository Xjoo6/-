from flask_sqlalchemy import SQLAlchemy

try:
    from flask_migrate import Migrate
except ImportError:
    Migrate = None

db = SQLAlchemy()
migrate = Migrate() if Migrate else None
