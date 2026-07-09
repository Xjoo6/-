from flask import Flask, g, request, send_from_directory
from flask_cors import CORS
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash

from config import Config
from extensions import db, migrate
from models import ClassSchedule, ClassScheduleLeaveRequest, ClassScheduleSubmitTask, InspectionAssignment, PersonCategory, RegistrationField, RegistrationRequest, ScheduleResult, Template, TemplateCheckItem, TemplateItem, User
from routes import (
    abnormal_routes,
    ai_routes,
    auth_routes,
    class_schedule_routes,
    dashboard_routes,
    group_routes,
    inspection_routes,
    location_routes,
    log_routes,
    my_routes,
    person_routes,
    rule_template_routes,
    schedule_routes,
    template_routes,
    week_routes,
)
from utils.auth import verify_token
from utils.response import fail


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    CORS(app)
    db.init_app(app)
    if migrate:
        migrate.init_app(app, db)

    register_auth_guard(app)
    register_blueprints(app)
    register_commands(app)
    ensure_runtime_tables(app)

    @app.get("/api/health")
    def health():
        return {"code": 0, "message": "ok", "data": {"service": "campus-schedule-system"}}

    @app.get("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    return app


def register_auth_guard(app):
    @app.before_request
    def auth_guard():
        if request.method == "OPTIONS":
            return None
        public_paths = {
            "/api/login",
            "/api/logout",
            "/api/health",
            "/api/register",
            "/api/registration-config",
        }
        if request.path in public_paths or request.path.startswith("/uploads/"):
            return None
        if not request.path.startswith("/api/"):
            return None

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return fail("请先登录", 401)
        user, error = verify_token(auth_header[7:])
        if error:
            return fail(error, 401)
        g.current_user = user

        if user.role == "admin":
            return None

        if not person_path_allowed(request.path, request.method):
            return fail("无权限访问后台管理接口", 403)
        return None


def person_path_allowed(path, method):
    always_allowed = {
        "/api/user/info",
        "/api/user/change-password",
    }
    if path in always_allowed:
        return True
    if path.startswith("/api/my/"):
        return True
    if path in {
        "/api/class-schedules/upload-image",
        "/api/class-schedules/recognize",
        "/api/class-schedules/confirm",
        "/api/inspections/upload-image",
    }:
        return True
    if path.startswith("/api/inspections/") and path.endswith("/submit-result") and method == "POST":
        return True
    return False


def register_blueprints(app):
    app.register_blueprint(auth_routes.bp)
    app.register_blueprint(ai_routes.bp)
    app.register_blueprint(person_routes.bp)
    app.register_blueprint(rule_template_routes.bp)
    app.register_blueprint(group_routes.bp)
    app.register_blueprint(location_routes.bp)
    app.register_blueprint(class_schedule_routes.bp)
    app.register_blueprint(template_routes.bp)
    app.register_blueprint(week_routes.bp)
    app.register_blueprint(schedule_routes.bp)
    app.register_blueprint(inspection_routes.bp)
    app.register_blueprint(abnormal_routes.bp)
    app.register_blueprint(dashboard_routes.bp)
    app.register_blueprint(log_routes.bp)
    app.register_blueprint(my_routes.bp)


def ensure_runtime_tables(app):
    with app.app_context():
        ClassScheduleSubmitTask.__table__.create(db.engine, checkfirst=True)
        ClassScheduleLeaveRequest.__table__.create(db.engine, checkfirst=True)
        RegistrationRequest.__table__.create(db.engine, checkfirst=True)
        RegistrationField.__table__.create(db.engine, checkfirst=True)
        ensure_class_schedule_columns()
        ensure_class_schedule_submit_task_columns()
        ensure_registration_request_columns()
        ensure_template_columns()
        ensure_schedule_result_columns()
        ensure_inspection_assignment_columns()
        ensure_inspection_text_columns()
        seed_registration_fields()
        db.session.commit()


def ensure_registration_request_columns():
    inspector = inspect(db.engine)
    columns = {column["name"] for column in inspector.get_columns("registration_request")}
    if "extra_fields" not in columns:
        db.session.execute(text("ALTER TABLE registration_request ADD COLUMN extra_fields TEXT"))


def ensure_class_schedule_columns():
    inspector = inspect(db.engine)
    if not inspector.has_table("class_schedule"):
        return
    columns = {column["name"] for column in inspector.get_columns("class_schedule")}
    if "leave_status" not in columns:
        db.session.execute(text("ALTER TABLE class_schedule ADD COLUMN leave_status VARCHAR(32) DEFAULT 'normal'"))


def ensure_class_schedule_submit_task_columns():
    inspector = inspect(db.engine)
    if not inspector.has_table("class_schedule_submit_task"):
        return
    columns = {column["name"] for column in inspector.get_columns("class_schedule_submit_task")}
    if "person_ids" not in columns:
        db.session.execute(text("ALTER TABLE class_schedule_submit_task ADD COLUMN person_ids TEXT"))


def ensure_template_columns():
    inspector = inspect(db.engine)
    if not inspector.has_table("template"):
        return
    columns = {column["name"] for column in inspector.get_columns("template")}
    if "duty_config" not in columns:
        db.session.execute(text("ALTER TABLE template ADD COLUMN duty_config TEXT"))
    if "work_config" not in columns:
        db.session.execute(text("ALTER TABLE template ADD COLUMN work_config TEXT"))


def ensure_schedule_result_columns():
    inspector = inspect(db.engine)
    if not inspector.has_table("schedule_result"):
        return
    columns = {column["name"] for column in inspector.get_columns("schedule_result")}
    if "member_input_required" not in columns:
        db.session.execute(text("ALTER TABLE schedule_result ADD COLUMN member_input_required BOOLEAN DEFAULT 0"))
    if "member_input_content" not in columns:
        db.session.execute(text("ALTER TABLE schedule_result ADD COLUMN member_input_content TEXT"))
    if "member_input_file_url" not in columns:
        db.session.execute(text("ALTER TABLE schedule_result ADD COLUMN member_input_file_url VARCHAR(255)"))
    if "member_input_submitted_at" not in columns:
        db.session.execute(text("ALTER TABLE schedule_result ADD COLUMN member_input_submitted_at DATETIME"))


def ensure_inspection_assignment_columns():
    inspector = inspect(db.engine)
    if not inspector.has_table("inspection_assignment"):
        return
    columns = {column["name"] for column in inspector.get_columns("inspection_assignment")}
    if "special_note" not in columns:
        db.session.execute(text("ALTER TABLE inspection_assignment ADD COLUMN special_note TEXT"))
    if "special_image_url" not in columns:
        db.session.execute(text("ALTER TABLE inspection_assignment ADD COLUMN special_image_url VARCHAR(255)"))
    if "submitted_at" not in columns:
        db.session.execute(text("ALTER TABLE inspection_assignment ADD COLUMN submitted_at DATETIME"))


def ensure_inspection_text_columns():
    inspector = inspect(db.engine)
    if db.engine.dialect.name not in {"mysql", "mariadb"}:
        return
    if inspector.has_table("inspection_result"):
        db.session.execute(text("ALTER TABLE inspection_result MODIFY COLUMN remark TEXT"))
    if inspector.has_table("abnormal_record"):
        db.session.execute(text("ALTER TABLE abnormal_record MODIFY COLUMN abnormal_desc TEXT"))
        db.session.execute(text("ALTER TABLE abnormal_record MODIFY COLUMN remark TEXT"))


def seed_registration_fields():
    defaults = [
        ("name", "姓名", "text", True, True, True, [], 10),
        ("phone", "手机号", "text", False, True, True, [], 20),
        ("college", "学院", "select", False, True, True, [], 30),
        ("class_name", "班级", "text", False, True, True, [], 40),
    ]
    existing = {item.field_key for item in RegistrationField.query.all()}
    for field_key, field_label, field_type, required, enabled, builtin, options, sort_order in defaults:
        if field_key in existing:
            continue
        db.session.add(RegistrationField(
            field_key=field_key,
            field_label=field_label,
            field_type=field_type,
            required=required,
            enabled=enabled,
            builtin=builtin,
            options="[]",
            sort_order=sort_order,
        ))


def register_commands(app):
    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        seed_data()
        db.session.commit()
        print("Database initialized.")

    @app.cli.command("seed-demo")
    def seed_demo():
        from services.demo_seed_service import seed_demo_data

        db.create_all()
        result = seed_demo_data()
        print(f"Demo data initialized: {result}")


def seed_data():
    if not User.query.filter_by(username="admin").first():
        db.session.add(User(
            username="admin",
            password=generate_password_hash("admin123"),
            real_name="系统管理员",
            role="admin",
            status="enabled",
        ))

    existing_categories = {item.category_name for item in PersonCategory.query.all()}
    for name in ["教务处助理", "运维部助理"]:
        if name not in existing_categories:
            db.session.add(PersonCategory(category_name=name, description=f"默认类别：{name}", status="enabled"))

    if not Template.query.filter_by(template_name="教学楼周值班表示例").first():
        template = Template(
            template_name="教学楼周值班表示例",
            template_type="duty",
            description="按星期和节次生成周值班表",
            status="enabled",
        )
        db.session.add(template)
        db.session.flush()
        slots = [
            ("第一二节", 1, 2),
            ("第三四节", 3, 4),
            ("第七八节", 7, 8),
            ("第九十节", 9, 10),
            ("晚自习", 12, 13),
        ]
        order = 1
        for weekday in range(1, 6):
            for name, start, end in slots:
                db.session.add(TemplateItem(
                    template_id=template.id,
                    item_name="二三教值班",
                    weekday=weekday,
                    time_slot=name,
                    start_section=start,
                    end_section=end,
                    need_people=1,
                    required_task_type="值班",
                    sort_order=order,
                ))
                order += 1

    if not Template.query.filter_by(template_name="教室设备巡检示例").first():
        template = Template(
            template_name="教室设备巡检示例",
            template_type="inspection",
            description="电脑、话筒、网络、投影仪等基础检查",
            status="enabled",
        )
        db.session.add(template)
        db.session.flush()
        for order, item_name in enumerate(["电脑能否正常开机", "话筒声音是否正常", "网络是否正常", "投影仪是否正常"], start=1):
            db.session.add(TemplateCheckItem(
                template_id=template.id,
                item_name=item_name,
                item_type="normal_abnormal",
                required=True,
                default_value="待检查",
                sort_order=order,
            ))
        db.session.add(TemplateCheckItem(
            template_id=template.id,
            item_name="异常说明",
            item_type="text",
            required=False,
            sort_order=99,
        ))


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
