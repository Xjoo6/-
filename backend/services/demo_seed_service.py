from werkzeug.security import generate_password_hash

from extensions import db
from models import (
    CheckLocation,
    ClassSchedule,
    GroupMember,
    Person,
    PersonCategory,
    ScheduleRuleTemplate,
    Template,
    TemplateCheckItem,
    TemplateItem,
    User,
    WorkGroup,
)
from utils.model import json_dumps


DEMO_PEOPLE = [
    ("张浩然", "15700005205", "信息工程学院", "计科2301", "20230001", "运维部助理", ["值班", "巡检", "设备检查", "听安排"]),
    ("田泳", "18300004114", "信息工程学院", "计科2302", "20230002", "运维部助理", ["值班", "巡检", "听安排"]),
    ("刘军相", "15600003001", "软件学院", "软件2301", "20230003", "运维部助理", ["值班", "设备检查"]),
    ("杨浩", "15500003002", "软件学院", "软件2301", "20230004", "教务处助理", ["安检", "考试保障", "听安排"]),
    ("杨怡轩", "15500003003", "管理学院", "工商2301", "20230005", "教务处助理", ["值班", "考场布置", "听安排"]),
    ("陈俊宇", "15500003004", "管理学院", "工商2302", "20230006", "运维部助理", ["值班", "巡检"]),
    ("杨一凡", "15500003005", "信息工程学院", "网络2301", "20230007", "运维部助理", ["值班", "巡检", "听安排"]),
    ("明旺涛", "15500003006", "信息工程学院", "网络2301", "20230008", "运维部助理", ["值班", "设备检查"]),
]


def ensure_category(name):
    category = PersonCategory.query.filter_by(category_name=name).first()
    if not category:
        category = PersonCategory(category_name=name, status="enabled", description=f"演示类别：{name}")
        db.session.add(category)
        db.session.flush()
    return category


def seed_demo_data():
    categories = {name: ensure_category(name) for name in ["教务处助理", "运维部助理"]}

    people = {}
    for name, phone, college, class_name, student_no, category_name, task_types in DEMO_PEOPLE:
        person = Person.query.filter_by(student_no=student_no).first()
        if not person:
            person = Person(
                name=name,
                phone=phone,
                college=college,
                class_name=class_name,
                student_no=student_no,
                category_id=categories[category_name].id,
                task_types=json_dumps(task_types),
                max_task_count=4,
                status="enabled",
                remark="演示人员",
            )
            db.session.add(person)
            db.session.flush()
        people[name] = person

        user = User.query.filter_by(person_id=person.id).first()
        if not user:
            db.session.add(User(
                username=student_no,
                password=generate_password_hash("123456"),
                real_name=name,
                role="person",
                phone=phone,
                status="enabled",
                person_id=person.id,
            ))

    group = WorkGroup.query.filter_by(group_name="二三教值班组").first()
    if not group:
        group = WorkGroup(
            group_name="二三教值班组",
            category_id=categories["运维部助理"].id,
            leader_id=people["张浩然"].id,
            status="enabled",
            remark="演示小组",
        )
        db.session.add(group)
        db.session.flush()
    for person in [people["张浩然"], people["田泳"], people["刘军相"], people["陈俊宇"], people["杨一凡"], people["明旺涛"]]:
        if not GroupMember.query.filter_by(group_id=group.id, person_id=person.id).first():
            db.session.add(GroupMember(group_id=group.id, person_id=person.id, role="member"))

    for building, rooms in {
        "二教": ["2118", "2119", "2120", "2210", "2211", "2301"],
        "三教": ["3105", "3106", "3201", "3301"],
    }.items():
        for room in rooms:
            if not CheckLocation.query.filter_by(location_name=room, building=building).first():
                db.session.add(CheckLocation(
                    location_name=room,
                    building=building,
                    floor=room[1],
                    location_type="教室",
                    status="enabled",
                    remark="演示地点",
                ))

    seed_class_schedules(people)
    duty_template = seed_duty_template(categories, group)
    inspection_template = seed_inspection_template()
    seed_rule_templates(people)

    db.session.commit()
    return {
        "people": len(people),
        "group": group.group_name,
        "duty_template": duty_template.template_name,
        "inspection_template": inspection_template.template_name,
    }


def seed_class_schedules(people):
    demo_courses = [
        ("张浩然", 1, 1, 2, "数据库原理", "二教2118"),
        ("田泳", 2, 3, 4, "计算机网络", "三教3105"),
        ("刘军相", 3, 7, 8, "软件工程", "二教2210"),
        ("杨浩", 1, 3, 4, "大学英语", "三教3201"),
        ("陈俊宇", 4, 9, 10, "操作系统", "二教2301"),
    ]
    for name, weekday, start, end, course, classroom in demo_courses:
        person = people[name]
        exists = ClassSchedule.query.filter_by(
            person_id=person.id,
            semester="2025-2026-2",
            week_no=20,
            weekday=weekday,
            start_section=start,
            end_section=end,
        ).first()
        if not exists:
            db.session.add(ClassSchedule(
                person_id=person.id,
                semester="2025-2026-2",
                week_no=20,
                weekday=weekday,
                start_section=start,
                end_section=end,
                course_name=course,
                classroom=classroom,
                source_type="manual",
            ))


def seed_duty_template(categories, group):
    template = Template.query.filter_by(template_name="第20周二三教值班表示例").first()
    if not template:
        template = Template(
            template_name="第20周二三教值班表示例",
            template_type="duty",
            description="演示：按星期和节次生成周值班表",
            status="enabled",
        )
        db.session.add(template)
        db.session.flush()
    if TemplateItem.query.filter_by(template_id=template.id).count() == 0:
        slots = [
            ("第一二节", 1, 2),
            ("第三四节", 3, 4),
            ("第七八节", 7, 8),
            ("第九十节", 9, 10),
            ("晚自习", 12, 13),
        ]
        order = 1
        for weekday in range(1, 6):
            for label, start, end in slots:
                db.session.add(TemplateItem(
                    template_id=template.id,
                    item_name="二三教值班",
                    weekday=weekday,
                    time_slot=label,
                    start_section=start,
                    end_section=end,
                    need_people=1,
                    required_task_type="值班",
                    category_id=categories["运维部助理"].id,
                    group_id=group.id,
                    remark="演示值班",
                    sort_order=order,
                ))
                order += 1
    return template


def seed_inspection_template():
    template = Template.query.filter_by(template_name="教室设备巡检演示模板").first()
    if not template:
        template = Template(
            template_name="教室设备巡检演示模板",
            template_type="inspection",
            description="演示：电脑、话筒、网络、投影仪巡检",
            status="enabled",
        )
        db.session.add(template)
        db.session.flush()
    if TemplateCheckItem.query.filter_by(template_id=template.id).count() == 0:
        items = ["电脑能否正常开机", "话筒声音是否正常", "网络是否正常", "投影仪是否正常"]
        for index, name in enumerate(items, start=1):
            db.session.add(TemplateCheckItem(
                template_id=template.id,
                item_name=name,
                item_type="normal_abnormal",
                required=True,
                default_value="正常",
                sort_order=index,
            ))
        db.session.add(TemplateCheckItem(
            template_id=template.id,
            item_name="异常说明",
            item_type="text",
            required=False,
            sort_order=99,
        ))
    return template


def seed_rule_templates(people):
    rules = [
        (
            "普通周值班规则",
            "每日最多1次，避免同日连续节次",
            {
                "max_daily_count": 1,
                "avoid_continuous_sections": True,
                "preferred_person_ids": [people["张浩然"].id],
                "excluded_person_ids": [],
                "evening_excluded_person_ids": [people["田泳"].id],
            },
        ),
        (
            "晚自习宽松规则",
            "每日最多2次，允许连续，晚自习不额外排除",
            {
                "max_daily_count": 2,
                "avoid_continuous_sections": False,
                "preferred_person_ids": [],
                "excluded_person_ids": [],
                "evening_excluded_person_ids": [],
            },
        ),
    ]
    for name, description, config in rules:
        if not ScheduleRuleTemplate.query.filter_by(rule_name=name).first():
            db.session.add(ScheduleRuleTemplate(
                rule_name=name,
                description=description,
                rule_config=json_dumps(config),
                status="enabled",
            ))
