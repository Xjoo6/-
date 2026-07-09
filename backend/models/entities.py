from datetime import datetime, timedelta

from extensions import db
from utils.model import json_dumps, json_loads, to_dict


class SerializerMixin:
    def to_dict(self):
        return to_dict(self)


class User(db.Model, SerializerMixin):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    real_name = db.Column(db.String(64))
    role = db.Column(db.String(32), default="person")
    phone = db.Column(db.String(32))
    status = db.Column(db.String(32), default="enabled")
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    person = db.relationship("Person")


class RegistrationRequest(db.Model, SerializerMixin):
    __tablename__ = "registration_request"

    id = db.Column(db.Integer, primary_key=True)
    student_no = db.Column(db.String(64), nullable=False, index=True)
    password = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(64))
    phone = db.Column(db.String(32))
    college = db.Column(db.String(100))
    class_name = db.Column(db.String(100))
    extra_fields = db.Column(db.Text)
    status = db.Column(db.String(32), default="pending", index=True)
    review_remark = db.Column(db.String(255))
    reviewed_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    reviewed_at = db.Column(db.DateTime)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"))
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    reviewer = db.relationship("User", foreign_keys=[reviewed_by])
    person = db.relationship("Person")
    user = db.relationship("User", foreign_keys=[user_id])

    def to_dict(self):
        data = to_dict(self)
        data.pop("password", None)
        data["extra_fields"] = json_loads(self.extra_fields, {})
        data["reviewer_name"] = self.reviewer.real_name if self.reviewer else None
        return data


class RegistrationField(db.Model, SerializerMixin):
    __tablename__ = "registration_field"

    id = db.Column(db.Integer, primary_key=True)
    field_key = db.Column(db.String(64), nullable=False, unique=True)
    field_label = db.Column(db.String(64), nullable=False)
    field_type = db.Column(db.String(32), default="text")
    required = db.Column(db.Boolean, default=False)
    enabled = db.Column(db.Boolean, default=True)
    builtin = db.Column(db.Boolean, default=False)
    options = db.Column(db.Text)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        data = to_dict(self)
        data["options"] = json_loads(self.options, [])
        return data


class PersonCategory(db.Model, SerializerMixin):
    __tablename__ = "person_category"

    id = db.Column(db.Integer, primary_key=True)
    category_name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.String(255))
    status = db.Column(db.String(32), default="enabled")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Person(db.Model, SerializerMixin):
    __tablename__ = "person"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False)
    phone = db.Column(db.String(32))
    college = db.Column(db.String(100))
    class_name = db.Column(db.String(100))
    student_no = db.Column(db.String(64), unique=True)
    category_id = db.Column(db.Integer, db.ForeignKey("person_category.id"))
    task_types = db.Column(db.Text)
    max_task_count = db.Column(db.Integer, default=3)
    status = db.Column(db.String(32), default="enabled")
    remark = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    category = db.relationship("PersonCategory", backref="persons")

    def to_dict(self):
        data = to_dict(self)
        data["task_types"] = json_loads(self.task_types)
        data["category_name"] = self.category.category_name if self.category else None
        return data


class WorkGroup(db.Model, SerializerMixin):
    __tablename__ = "work_group"

    id = db.Column(db.Integer, primary_key=True)
    group_name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("person_category.id"))
    leader_id = db.Column(db.Integer, db.ForeignKey("person.id"))
    status = db.Column(db.String(32), default="enabled")
    remark = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    category = db.relationship("PersonCategory")
    leader = db.relationship("Person")

    def to_dict(self):
        data = to_dict(self)
        data["category_name"] = self.category.category_name if self.category else None
        data["leader_name"] = self.leader.name if self.leader else None
        data["member_count"] = GroupMember.query.filter_by(group_id=self.id).count()
        return data


class GroupMember(db.Model, SerializerMixin):
    __tablename__ = "group_member"

    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("work_group.id"), nullable=False)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"), nullable=False)
    role = db.Column(db.String(32), default="member")
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)

    person = db.relationship("Person")
    group = db.relationship("WorkGroup")

    __table_args__ = (db.UniqueConstraint("group_id", "person_id", name="uq_group_person"),)

    def to_dict(self):
        data = to_dict(self)
        data["person_name"] = self.person.name if self.person else None
        data["phone"] = self.person.phone if self.person else None
        return data


class CheckLocation(db.Model, SerializerMixin):
    __tablename__ = "check_location"

    id = db.Column(db.Integer, primary_key=True)
    location_name = db.Column(db.String(100), nullable=False)
    building = db.Column(db.String(100))
    floor = db.Column(db.String(32))
    location_type = db.Column(db.String(64))
    status = db.Column(db.String(32), default="enabled")
    remark = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SemesterWeek(db.Model, SerializerMixin):
    __tablename__ = "semester_week"

    id = db.Column(db.Integer, primary_key=True)
    semester = db.Column(db.String(64), nullable=False)
    week_no = db.Column(db.Integer, nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    is_current = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(32), default="enabled")
    remark = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint("semester", "week_no", name="uq_semester_week"),)


class ClassSchedule(db.Model, SerializerMixin):
    __tablename__ = "class_schedule"

    id = db.Column(db.Integer, primary_key=True)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"), nullable=False)
    semester = db.Column(db.String(64))
    week_no = db.Column(db.Integer)
    weekday = db.Column(db.Integer, nullable=False)
    start_section = db.Column(db.Integer, nullable=False)
    end_section = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.String(16))
    end_time = db.Column(db.String(16))
    course_name = db.Column(db.String(100))
    classroom = db.Column(db.String(100))
    teacher = db.Column(db.String(64))
    source_type = db.Column(db.String(32), default="manual")
    leave_status = db.Column(db.String(32), default="normal")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    person = db.relationship("Person")

    def to_dict(self):
        data = to_dict(self)
        data["person_name"] = self.person.name if self.person else None
        latest_leave = ClassScheduleLeaveRequest.query.filter_by(class_schedule_id=self.id).order_by(
            ClassScheduleLeaveRequest.id.desc()
        ).first()
        data["leave_request"] = latest_leave.to_dict(include_schedule=False) if latest_leave else None
        return data


class ClassScheduleLeaveRequest(db.Model, SerializerMixin):
    __tablename__ = "class_schedule_leave_request"

    id = db.Column(db.Integer, primary_key=True)
    class_schedule_id = db.Column(db.Integer, db.ForeignKey("class_schedule.id"), nullable=False, index=True)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"), nullable=False, index=True)
    reason = db.Column(db.Text)
    status = db.Column(db.String(32), default="pending", index=True)
    review_remark = db.Column(db.String(255))
    reviewed_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    reviewed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    class_schedule = db.relationship("ClassSchedule")
    person = db.relationship("Person")
    reviewer = db.relationship("User")

    def to_dict(self, include_schedule=True):
        data = to_dict(self)
        data["person_name"] = self.person.name if self.person else None
        data["reviewer_name"] = self.reviewer.real_name if self.reviewer else None
        if include_schedule and self.class_schedule:
            schedule = to_dict(self.class_schedule)
            schedule["person_name"] = self.person.name if self.person else None
            data["class_schedule"] = schedule
        return data


class ScheduleUploadRecord(db.Model, SerializerMixin):
    __tablename__ = "schedule_upload_record"

    id = db.Column(db.Integer, primary_key=True)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"), nullable=False)
    file_url = db.Column(db.String(255))
    file_type = db.Column(db.String(32))
    recognize_status = db.Column(db.String(32), default="pending")
    recognize_result = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ClassScheduleSubmitTask(db.Model, SerializerMixin):
    __tablename__ = "class_schedule_submit_task"

    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(120), nullable=False)
    semester = db.Column(db.String(64), nullable=False)
    week_count = db.Column(db.Integer, default=30)
    allowed_weeks = db.Column(db.Text)
    person_ids = db.Column(db.Text)
    first_monday = db.Column(db.Date)
    status = db.Column(db.String(32), default="draft")
    remark = db.Column(db.String(255))
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    creator = db.relationship("User")

    def to_dict(self):
        data = to_dict(self)
        weeks = json_loads(self.allowed_weeks, [])
        week_count = self.week_count or 30
        data["allowed_weeks"] = weeks or list(range(1, week_count + 1))
        data["person_ids"] = json_loads(self.person_ids, [])
        data["week_items"] = []
        for week_no in range(1, week_count + 1):
            start_date = self.first_monday + timedelta(days=(week_no - 1) * 7) if self.first_monday else None
            end_date = start_date + timedelta(days=6) if start_date else None
            data["week_items"].append({
                "id": f"task-{self.id}-{week_no}",
                "semester": self.semester,
                "week_no": week_no,
                "start_date": start_date.isoformat() if start_date else "",
                "end_date": end_date.isoformat() if end_date else "",
                "is_current": False,
                "status": "enabled",
            })
        data["creator_name"] = self.creator.real_name if self.creator else None
        return data


class Template(db.Model, SerializerMixin):
    __tablename__ = "template"

    id = db.Column(db.Integer, primary_key=True)
    template_name = db.Column(db.String(120), nullable=False)
    template_type = db.Column(db.String(32), nullable=False)
    description = db.Column(db.String(255))
    duty_config = db.Column(db.Text)
    work_config = db.Column(db.Text)
    status = db.Column(db.String(32), default="enabled")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class TemplateItem(db.Model, SerializerMixin):
    __tablename__ = "template_item"

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey("template.id"), nullable=False)
    item_name = db.Column(db.String(120), nullable=False)
    date = db.Column(db.Date)
    weekday = db.Column(db.Integer)
    time_slot = db.Column(db.String(64))
    start_section = db.Column(db.Integer)
    end_section = db.Column(db.Integer)
    location_name = db.Column(db.String(120))
    need_people = db.Column(db.Integer, default=1)
    required_task_type = db.Column(db.String(64))
    category_id = db.Column(db.Integer, db.ForeignKey("person_category.id"))
    group_id = db.Column(db.Integer, db.ForeignKey("work_group.id"))
    remark = db.Column(db.String(255))
    sort_order = db.Column(db.Integer, default=0)


class TemplateCheckItem(db.Model, SerializerMixin):
    __tablename__ = "template_check_item"

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey("template.id"), nullable=False)
    item_name = db.Column(db.String(120), nullable=False)
    item_type = db.Column(db.String(64), nullable=False)
    options = db.Column(db.Text)
    required = db.Column(db.Boolean, default=False)
    default_value = db.Column(db.String(255))
    sort_order = db.Column(db.Integer, default=0)
    remark = db.Column(db.String(255))


class ScheduleTask(db.Model, SerializerMixin):
    __tablename__ = "schedule_task"

    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(120), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey("template.id"))
    task_type = db.Column(db.String(32), default="work")
    schedule_mode = db.Column(db.String(32), default="rule")
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(32), default="draft")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ScheduleResult(db.Model, SerializerMixin):
    __tablename__ = "schedule_result"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("schedule_task.id"), nullable=False)
    date = db.Column(db.Date)
    weekday = db.Column(db.Integer)
    time_slot = db.Column(db.String(64))
    start_section = db.Column(db.Integer)
    end_section = db.Column(db.Integer)
    position_name = db.Column(db.String(120))
    location_id = db.Column(db.Integer, db.ForeignKey("check_location.id"))
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"))
    phone = db.Column(db.String(32))
    conflict_status = db.Column(db.String(32), default="normal")
    conflict_reason = db.Column(db.String(255))
    remark = db.Column(db.String(255))
    member_input_required = db.Column(db.Boolean, default=False)
    member_input_content = db.Column(db.Text)
    member_input_file_url = db.Column(db.String(255))
    member_input_submitted_at = db.Column(db.DateTime)
    status = db.Column(db.String(32), default="draft")

    person = db.relationship("Person")
    location = db.relationship("CheckLocation")

    def to_dict(self):
        data = to_dict(self)
        data["person_name"] = self.person.name if self.person else None
        data["college"] = self.person.college if self.person else None
        data["class_name"] = self.person.class_name if self.person else None
        data["student_no"] = self.person.student_no if self.person else None
        data["location_name"] = self.location.location_name if self.location else None
        return data


class ScheduleRuleTemplate(db.Model, SerializerMixin):
    __tablename__ = "schedule_rule_template"

    id = db.Column(db.Integer, primary_key=True)
    rule_name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255))
    rule_config = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(32), default="enabled")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        data = to_dict(self)
        data["rule_config"] = json_loads(self.rule_config, {})
        return data


class ScheduleGenerationConfig(db.Model, SerializerMixin):
    __tablename__ = "schedule_generation_config"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("schedule_task.id"), nullable=False, unique=True)
    schedule_mode = db.Column(db.String(32), default="rule")
    payload = db.Column(db.Text, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        data = to_dict(self)
        data["payload"] = json_loads(self.payload, {})
        return data


class InspectionTask(db.Model, SerializerMixin):
    __tablename__ = "inspection_task"

    id = db.Column(db.Integer, primary_key=True)
    task_name = db.Column(db.String(120), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey("template.id"), nullable=False)
    location_range = db.Column(db.Text)
    group_id = db.Column(db.Integer, db.ForeignKey("work_group.id"))
    category_id = db.Column(db.Integer, db.ForeignKey("person_category.id"))
    status = db.Column(db.String(32), default="draft")
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class InspectionAssignment(db.Model, SerializerMixin):
    __tablename__ = "inspection_assignment"

    id = db.Column(db.Integer, primary_key=True)
    inspection_task_id = db.Column(db.Integer, db.ForeignKey("inspection_task.id"), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey("check_location.id"), nullable=False)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"), nullable=False)
    status = db.Column(db.String(32), default="pending")
    special_note = db.Column(db.Text)
    special_image_url = db.Column(db.String(255))
    submitted_at = db.Column(db.DateTime)

    location = db.relationship("CheckLocation")
    person = db.relationship("Person")

    def to_dict(self):
        data = to_dict(self)
        data["location_name"] = self.location.location_name if self.location else None
        data["person_name"] = self.person.name if self.person else None
        return data


class InspectionResult(db.Model, SerializerMixin):
    __tablename__ = "inspection_result"

    id = db.Column(db.Integer, primary_key=True)
    inspection_task_id = db.Column(db.Integer, db.ForeignKey("inspection_task.id"), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey("check_location.id"), nullable=False)
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"), nullable=False)
    check_item_id = db.Column(db.Integer, db.ForeignKey("template_check_item.id"), nullable=False)
    result_value = db.Column(db.Text)
    remark = db.Column(db.Text)
    image_url = db.Column(db.String(255))
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)


class AbnormalRecord(db.Model, SerializerMixin):
    __tablename__ = "abnormal_record"

    id = db.Column(db.Integer, primary_key=True)
    inspection_task_id = db.Column(db.Integer, db.ForeignKey("inspection_task.id"))
    location_id = db.Column(db.Integer, db.ForeignKey("check_location.id"))
    person_id = db.Column(db.Integer, db.ForeignKey("person.id"))
    check_item_name = db.Column(db.String(120))
    abnormal_desc = db.Column(db.Text)
    image_url = db.Column(db.String(255))
    process_status = db.Column(db.String(32), default="pending")
    remark = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    location = db.relationship("CheckLocation")
    person = db.relationship("Person")

    def to_dict(self):
        data = to_dict(self)
        data["location_name"] = self.location.location_name if self.location else None
        data["person_name"] = self.person.name if self.person else None
        return data


class AiScheduleLog(db.Model, SerializerMixin):
    __tablename__ = "ai_schedule_log"

    id = db.Column(db.Integer, primary_key=True)
    schedule_type = db.Column(db.String(32))
    template_id = db.Column(db.Integer, db.ForeignKey("template.id"))
    input_prompt = db.Column(db.Text)
    ai_result = db.Column(db.Text)
    check_result = db.Column(db.Text)
    operator_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    status = db.Column(db.String(32), default="draft")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SyncLog(db.Model, SerializerMixin):
    __tablename__ = "sync_log"

    id = db.Column(db.Integer, primary_key=True)
    sync_type = db.Column(db.String(64))
    source_table = db.Column(db.String(64))
    target_module = db.Column(db.String(64))
    operation = db.Column(db.String(64))
    operator_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    sync_time = db.Column(db.DateTime, default=datetime.utcnow)
    result = db.Column(db.String(255))


class OperationLog(db.Model, SerializerMixin):
    __tablename__ = "operation_log"

    id = db.Column(db.Integer, primary_key=True)
    operator_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    operation_type = db.Column(db.String(64))
    operation_content = db.Column(db.Text)
    ip_address = db.Column(db.String(64))
    result = db.Column(db.String(64), default="success")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
