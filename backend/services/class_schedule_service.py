from sqlalchemy import or_

from models import ClassSchedule


def has_class_conflict(person_id, weekday, start_section, end_section, semester=None, week_no=None):
    if not all([person_id, weekday, start_section, end_section]):
        return False
    query = ClassSchedule.query.filter(
        ClassSchedule.person_id == person_id,
        ClassSchedule.weekday == int(weekday),
        ClassSchedule.start_section <= int(end_section),
        ClassSchedule.end_section >= int(start_section),
        or_(ClassSchedule.leave_status.is_(None), ClassSchedule.leave_status != "approved"),
    )
    if semester:
        query = query.filter(ClassSchedule.semester == semester)
    if week_no:
        query = query.filter(ClassSchedule.week_no == int(week_no))
    return query.first() is not None
