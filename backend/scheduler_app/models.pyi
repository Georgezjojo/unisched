# scheduler_app/models.pyi
from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid
from datetime import datetime, date
from typing import Any, Optional, TYPE_CHECKING

# Forward declarations for type hints
if TYPE_CHECKING:
    from .models import (
        School, Department, Course, Unit, Lecturer, Student,
        Venue, Timetable, TimetableSlot, SchoolEvent, Notification,
        NotificationPreference, SystemLog, LecturerUnit, StudentUnit,
        StudentGroup, UnitGroup, LecturerAvailability, VenueAvailability,
        TimetableConstraint, Material, Grade, Attendance, Exam, Notice,
        LecturerDepartment
    )

class CustomUser(AbstractUser):
    user_id: uuid.UUID
    role: str
    phone_number: Optional[str]
    profile_picture: Optional[str]
    is_verified: bool
    objects: models.Manager['CustomUser']

class School(models.Model):
    school_id: uuid.UUID
    name: str
    code: str
    dean: Optional['CustomUser']
    created_at: datetime
    objects: models.Manager['School']
    departments: models.Manager['Department']
    venues: models.Manager['Venue']
    timetables: models.Manager['Timetable']
    events: models.Manager['SchoolEvent']
    def get_name_display(self) -> str: ...

class Department(models.Model):
    department_id: uuid.UUID
    name: str
    code: str
    school: 'School'
    hod: Optional['CustomUser']
    created_at: datetime
    objects: models.Manager['Department']
    courses: models.Manager['Course']
    lecturer_assignments: models.Manager['LecturerDepartment']
    lecturers: models.Manager['Lecturer']  # through LecturerDepartment

class Course(models.Model):
    course_id: uuid.UUID
    name: str
    code: str
    department: 'Department'
    level: str
    duration_years: int
    created_at: datetime
    objects: models.Manager['Course']
    units: models.Manager['Unit']
    students: models.Manager['Student']
    groups: models.Manager['StudentGroup']
    def get_level_display(self) -> str: ...

class Unit(models.Model):
    unit_id: uuid.UUID
    name: str
    code: str
    course: 'Course'
    unit_type: str
    credit_hours: int
    weekly_hours: int
    semester: int
    year_of_study: int
    created_at: datetime
    objects: models.Manager['Unit']
    qualified_lecturers: models.Manager['LecturerUnit']
    enrolled_students: models.Manager['StudentUnit']
    timetable_slots: models.Manager['TimetableSlot']
    materials: models.Manager['Material']
    exams: models.Manager['Exam']
    unit_groups: models.Manager['UnitGroup']

class LecturerDepartment(models.Model):
    lecturer_department_id: uuid.UUID
    lecturer: 'Lecturer'
    department: 'Department'
    is_primary: bool
    assigned_at: datetime
    objects: models.Manager['LecturerDepartment']

class Lecturer(models.Model):
    lecturer_id: uuid.UUID
    user: 'CustomUser'
    departments: models.ManyToManyField['Department', 'LecturerDepartment']
    title: Optional[str]
    staff_id: Optional[str]
    specialization: Optional[str]
    max_weekly_hours: int
    office_location: Optional[str]
    availability_matrix: dict
    objects: models.Manager['Lecturer']
    teachable_units: models.Manager['LecturerUnit']
    timetable_slots: models.Manager['TimetableSlot']
    materials: models.Manager['Material']
    availabilities: models.Manager['LecturerAvailability']
    department_assignments: models.Manager['LecturerDepartment']
    def primary_department(self) -> Optional['Department']: ...

class LecturerUnit(models.Model):
    lecturer_unit_id: uuid.UUID
    lecturer: 'Lecturer'
    unit: 'Unit'
    preference_score: int
    is_primary: bool
    assigned_at: datetime
    objects: models.Manager['LecturerUnit']

class Student(models.Model):
    student_id: uuid.UUID
    user: 'CustomUser'
    registration_number: str
    course: 'Course'
    year_of_study: int
    current_semester: int
    enrollment_date: date
    group: Optional['StudentGroup']
    objects: models.Manager['Student']
    enrolled_units: models.Manager['StudentUnit']

class StudentUnit(models.Model):
    student_unit_id: uuid.UUID
    student: 'Student'
    unit: 'Unit'
    registration_date: datetime
    status: str
    objects: models.Manager['StudentUnit']
    grades: models.Manager['Grade']
    attendances: models.Manager['Attendance']

class StudentGroup(models.Model):
    group_id: uuid.UUID
    name: str
    course: 'Course'
    year_of_study: int
    capacity: int
    created_at: datetime
    objects: models.Manager['StudentGroup']
    students: models.Manager['Student']
    unit_groups: models.Manager['UnitGroup']

class UnitGroup(models.Model):
    unit_group_id: uuid.UUID
    unit: 'Unit'
    group: 'StudentGroup'
    created_at: datetime
    objects: models.Manager['UnitGroup']

class Venue(models.Model):
    venue_id: uuid.UUID
    name: str
    code: str
    venue_type: str
    capacity: int
    location: str
    school: 'School'
    facilities: list
    is_active: bool
    is_shared: bool
    created_at: datetime
    objects: models.Manager['Venue']
    timetable_slots: models.Manager['TimetableSlot']
    events: models.Manager['SchoolEvent']
    availabilities: models.Manager['VenueAvailability']

class Timetable(models.Model):
    timetable_id: uuid.UUID
    name: str
    semester: int
    academic_year: str
    school: 'School'
    status: str
    generated_by: Optional['CustomUser']
    generated_at: datetime
    published_at: Optional[datetime]
    ai_model_version: Optional[str]
    constraints_applied: dict
    objects: models.Manager['Timetable']
    slots: models.Manager['TimetableSlot']

class TimetableSlot(models.Model):
    slot_id: uuid.UUID
    timetable: 'Timetable'
    unit: 'Unit'
    lecturer: 'Lecturer'
    venue: 'Venue'
    day: str
    time_slot: str
    week_number: int
    topic: Optional[str]
    is_cat: bool
    cat_type: Optional[str]
    is_exam: bool
    created_at: datetime
    objects: models.Manager['TimetableSlot']
    def get_day_display(self) -> str: ...
    def get_time_slot_display(self) -> str: ...

class SchoolEvent(models.Model):
    event_id: uuid.UUID
    title: str
    event_type: str
    venue: 'Venue'
    school: 'School'
    start_datetime: datetime
    end_datetime: datetime
    organizer: Optional['CustomUser']
    description: Optional[str]
    status: str
    created_at: datetime
    objects: models.Manager['SchoolEvent']
    def get_event_type_display(self) -> str: ...
    def get_status_display(self) -> str: ...

class Notification(models.Model):
    notification_id: uuid.UUID
    user: 'CustomUser'
    notification_type: str
    channel: str
    title: str
    message: str
    priority: str
    data: dict
    sent_via_sms: bool
    sent_via_email: bool
    read: bool
    important: bool
    scheduled_for: datetime
    sent_at: Optional[datetime]
    is_active: bool
    created_at: datetime
    objects: models.Manager['Notification']
    def get_notification_type_display(self) -> str: ...
    def get_channel_display(self) -> str: ...
    def get_priority_display(self) -> str: ...

class NotificationPreference(models.Model):
    preference_id: uuid.UUID
    user: 'CustomUser'
    email_notifications: bool
    sms_notifications: bool
    push_notifications: bool
    morning_reminder: bool
    pre_class_reminder: bool
    venue_change_alerts: bool
    timetable_update_alerts: bool
    created_at: datetime
    objects: models.Manager['NotificationPreference']

class SystemLog(models.Model):
    log_id: uuid.UUID
    log_type: str
    user: Optional['CustomUser']
    action: str
    details: dict
    ip_address: Optional[str]
    created_at: datetime
    objects: models.Manager['SystemLog']
    def get_log_type_display(self) -> str: ...

class LecturerAvailability(models.Model):
    lecturer_availability_id: uuid.UUID
    lecturer: 'Lecturer'
    day_of_week: str
    start_time: datetime.time
    end_time: datetime.time
    is_preferred: bool
    created_at: datetime
    objects: models.Manager['LecturerAvailability']
    def get_day_of_week_display(self) -> str: ...

class VenueAvailability(models.Model):
    venue_availability_id: uuid.UUID
    venue: 'Venue'
    day_of_week: str
    start_time: datetime.time
    end_time: datetime.time
    is_maintenance: bool
    created_at: datetime
    objects: models.Manager['VenueAvailability']
    def get_day_of_week_display(self) -> str: ...

class TimetableConstraint(models.Model):
    constraint_id: uuid.UUID
    key: str
    value: str
    description: str
    constraint_type: str
    is_active: bool
    created_at: datetime
    objects: models.Manager['TimetableConstraint']
    def get_constraint_type_display(self) -> str: ...

class Material(models.Model):
    material_id: uuid.UUID
    unit: 'Unit'
    lecturer: 'Lecturer'
    title: str
    material_type: str
    description: Optional[str]
    file_url: str
    uploaded_at: datetime
    is_active: bool
    objects: models.Manager['Material']
    def get_material_type_display(self) -> str: ...

class Grade(models.Model):
    grade_id: uuid.UUID
    student_unit: 'StudentUnit'
    cat1: Optional[float]
    cat2: Optional[float]
    exam: Optional[float]
    total: Optional[float]
    grade: Optional[str]
    remarks: Optional[str]
    created_at: datetime
    updated_at: datetime
    objects: models.Manager['Grade']

class Attendance(models.Model):
    attendance_id: uuid.UUID
    student_unit: 'StudentUnit'
    date: date
    status: str
    remark: Optional[str]
    marked_by: Optional['Lecturer']
    created_at: datetime
    objects: models.Manager['Attendance']
    def get_status_display(self) -> str: ...

class Exam(models.Model):
    exam_id: uuid.UUID
    unit: 'Unit'
    exam_type: str
    date: date
    start_time: datetime.time
    end_time: datetime.time
    venue: Optional['Venue']
    duration_minutes: int
    seat_number: Optional[str]
    created_at: datetime
    objects: models.Manager['Exam']
    def get_exam_type_display(self) -> str: ...

class Notice(models.Model):
    notice_id: uuid.UUID
    title: str
    content: str
    notice_type: str
    important: bool
    target_roles: list
    created_by: Optional['CustomUser']
    created_at: datetime
    expires_at: Optional[datetime]
    is_active: bool
    objects: models.Manager['Notice']
    def get_notice_type_display(self) -> str: ...