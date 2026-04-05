from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid

class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('admin', 'System Administrator'),
        ('timetable_head', 'Head of Timetabling Department'),
        ('university_timetabler', 'University Timetabler'),
        ('hod', 'Head of Department'),
        ('dean', 'Dean'),
        ('lecturer', 'Lecturer'),
        ('student', 'Student'),
    )
    
    user_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='student', db_index=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['username']),
        ]
        
    def __str__(self) -> str:
        return f"{self.get_full_name()} ({self.role})"


class School(models.Model):
    SCHOOL_CHOICES = (
        ('agriculture', 'School of Agriculture'),
        ('pure_sciences', 'School of Pure & Applied Sciences'),
        ('business', 'School of Business & Economics'),
        ('nursing', 'School of Nursing'),
        ('education', 'School of Education & Social Sciences'),
        ('engineering', 'School of Engineering'),
        ('law', 'School of Law'),
    )
    
    school_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=100, choices=SCHOOL_CHOICES, unique=True)
    code = models.CharField(max_length=10, unique=True)
    dean = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='dean_of')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'schools'
        ordering = ['name']
        
    def __str__(self) -> str:
        return self.get_name_display()


class Department(models.Model):
    department_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=10, unique=True)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='departments')
    hod = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='head_of_department')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'departments'
        ordering = ['name']
        indexes = [
            models.Index(fields=['school']),
        ]
        
    def __str__(self) -> str:
        return f"{self.name} ({self.school.get_name_display()})"


class Course(models.Model):
    LEVEL_CHOICES = (
        ('1', 'Level 100'),
        ('2', 'Level 200'),
        ('3', 'Level 300'),
        ('4', 'Level 400'),
        ('5', 'Level 500'),
        ('6', 'Level 600'),
    )
    
    course_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='courses')
    level = models.CharField(max_length=1, choices=LEVEL_CHOICES)
    duration_years = models.IntegerField(default=4)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'courses'
        indexes = [
            models.Index(fields=['department', 'level']),
            models.Index(fields=['code']),
        ]
        
    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Unit(models.Model):
    UNIT_TYPE_CHOICES = (
        ('core', 'Core Unit'),
        ('elective', 'Elective Unit'),
        ('project', 'Project'),
        ('thesis', 'Thesis'),
    )
    
    unit_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=20, unique=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='units')
    unit_type = models.CharField(max_length=20, choices=UNIT_TYPE_CHOICES)
    credit_hours = models.IntegerField()
    weekly_hours = models.IntegerField()
    semester = models.IntegerField(choices=((1, 'Semester 1'), (2, 'Semester 2')))
    year_of_study = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'units'
        indexes = [
            models.Index(fields=['course', 'semester']),
            models.Index(fields=['code']),
        ]
        
    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class LecturerDepartment(models.Model):
    lecturer_department_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    lecturer = models.ForeignKey('Lecturer', on_delete=models.CASCADE, related_name='department_assignments')
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name='lecturer_assignments')
    is_primary = models.BooleanField(default=False)
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'lecturer_departments'
        unique_together = ['lecturer', 'department']
        indexes = [
            models.Index(fields=['lecturer']),
            models.Index(fields=['department']),
            models.Index(fields=['is_primary']),
        ]

    def __str__(self):
        primary = " (Primary)" if self.is_primary else ""
        return f"{self.lecturer} -> {self.department}{primary}"


class Lecturer(models.Model):
    lecturer_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='lecturer_profile')
    departments = models.ManyToManyField(
        Department,
        through=LecturerDepartment,
        related_name='lecturers',
        through_fields=('lecturer', 'department')
    )
    title = models.CharField(max_length=50, blank=True, null=True)
    staff_id = models.CharField(max_length=20, unique=True, blank=True, null=True)
    specialization = models.CharField(max_length=200, blank=True, null=True)
    max_weekly_hours = models.IntegerField(default=20)
    office_location = models.CharField(max_length=100, blank=True, null=True)
    availability_matrix = models.JSONField(default=dict)
    
    class Meta:
        db_table = 'lecturers'
        
    def __str__(self) -> str:
        return f"{self.title or ''} {self.user.get_full_name()}".strip()

    def primary_department(self):
        try:
            return self.department_assignments.get(is_primary=True).department
        except LecturerDepartment.DoesNotExist:
            return None


class LecturerUnit(models.Model):
    lecturer_unit_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name='teachable_units')
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='qualified_lecturers')
    preference_score = models.IntegerField(default=5)
    is_primary = models.BooleanField(default=False)
    assigned_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'lecturer_units'
        unique_together = ['lecturer', 'unit']
        indexes = [
            models.Index(fields=['lecturer']),
            models.Index(fields=['unit']),
        ]
        
    def __str__(self) -> str:
        return f"{self.lecturer} - {self.unit.code}"


class Venue(models.Model):
    VENUE_TYPE_CHOICES = (
        ('lecture_hall', 'Lecture Hall'),
        ('lab', 'Laboratory'),
        ('seminar_room', 'Seminar Room'),
        ('workshop', 'Workshop'),
        ('amphitheater', 'Amphitheater'),
    )
    
    venue_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)
    venue_type = models.CharField(max_length=20, choices=VENUE_TYPE_CHOICES)
    capacity = models.IntegerField()
    location = models.CharField(max_length=200)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='venues')
    facilities = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    is_shared = models.BooleanField(default=False, help_text="Available to all schools")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'venues'
        ordering = ['name']
        indexes = [
            models.Index(fields=['school', 'is_active']),
            models.Index(fields=['venue_type']),
            models.Index(fields=['is_shared']),
        ]
        
    def __str__(self) -> str:
        return f"{self.code} - {self.name} (Cap: {self.capacity})"


class Student(models.Model):
    student_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='student_profile')
    registration_number = models.CharField(max_length=50, unique=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='students')
    year_of_study = models.IntegerField()
    current_semester = models.IntegerField(choices=((1, 'Semester 1'), (2, 'Semester 2')))
    enrollment_date = models.DateField()
    group = models.ForeignKey('StudentGroup', on_delete=models.SET_NULL, null=True, blank=True, related_name='students')
    
    class Meta:
        db_table = 'students'
        indexes = [
            models.Index(fields=['course', 'year_of_study']),
            models.Index(fields=['registration_number']),
        ]
        
    def __str__(self) -> str:
        return f"{self.registration_number} - {self.user.get_full_name()}"


class StudentUnit(models.Model):
    STATUS_CHOICES = (
        ('registered', 'Registered'),
        ('dropped', 'Dropped'),
        ('completed', 'Completed'),
    )
    
    student_unit_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='enrolled_units')
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='enrolled_students')
    registration_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='registered', db_index=True)
    
    class Meta:
        db_table = 'student_units'
        unique_together = ['student', 'unit']
        indexes = [
            models.Index(fields=['student']),
            models.Index(fields=['unit']),
            models.Index(fields=['status']),
        ]
        
    def __str__(self) -> str:
        return f"{self.student.registration_number} - {self.unit.code}"


class StudentGroup(models.Model):
    group_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=50)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='groups')
    year_of_study = models.IntegerField()
    capacity = models.IntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'student_groups'
        unique_together = ['course', 'year_of_study', 'name']
        indexes = [
            models.Index(fields=['course', 'year_of_study']),
        ]

    def __str__(self):
        return self.name


class UnitGroup(models.Model):
    unit_group_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='unit_groups')
    group = models.ForeignKey(StudentGroup, on_delete=models.CASCADE, related_name='unit_groups')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'unit_groups'
        unique_together = ['unit', 'group']
        indexes = [
            models.Index(fields=['unit']),
            models.Index(fields=['group']),
        ]

    def __str__(self):
        return f"{self.unit.code} -> {self.group.name}"


class Timetable(models.Model):
    TIMETABLE_STATUS = (
        ('draft', 'Draft'),
        ('generated', 'Generated'),
        ('approved', 'Approved'),
        ('published', 'Published'),
        ('archived', 'Archived'),
    )
    
    timetable_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    name = models.CharField(max_length=200)
    semester = models.IntegerField(choices=((1, 'Semester 1'), (2, 'Semester 2')))
    academic_year = models.CharField(max_length=9)
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='timetables')
    status = models.CharField(max_length=20, choices=TIMETABLE_STATUS, default='draft', db_index=True)
    generated_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    generated_at = models.DateTimeField(auto_now_add=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_timetables')
    ai_model_version = models.CharField(max_length=50, blank=True, null=True)
    constraints_applied = models.JSONField(default=dict)
    
    class Meta:
        db_table = 'timetables'
        ordering = ['-generated_at']
        indexes = [
            models.Index(fields=['school', 'semester', 'academic_year']),
            models.Index(fields=['status']),
        ]
        
    def __str__(self) -> str:
        return self.name


class TimetableSlot(models.Model):
    DAY_CHOICES = (
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
    )
    
    TIME_SLOTS = (
        ('07:00-09:00', '7:00 AM - 9:00 AM'),
        ('09:00-11:00', '9:00 AM - 11:00 AM'),
        ('11:00-13:00', '11:00 AM - 1:00 PM'),
        ('13:00-15:00', '1:00 PM - 3:00 PM'),
        ('15:00-17:00', '3:00 PM - 5:00 PM'),
        ('17:00-19:00', '5:00 PM - 7:00 PM'),
    )
    
    CAT_TYPE_CHOICES = (
        ('cat1', 'CAT 1'),
        ('cat2', 'CAT 2'),
    )
    
    slot_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    timetable = models.ForeignKey(Timetable, on_delete=models.CASCADE, related_name='slots')
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='timetable_slots')
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name='timetable_slots')
    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name='timetable_slots')
    day = models.CharField(max_length=10, choices=DAY_CHOICES, db_index=True)
    time_slot = models.CharField(max_length=20, choices=TIME_SLOTS, db_index=True)
    week_number = models.IntegerField(db_index=True)
    topic = models.CharField(max_length=200, blank=True, null=True)
    is_cat = models.BooleanField(default=False)
    cat_type = models.CharField(max_length=10, blank=True, null=True, choices=CAT_TYPE_CHOICES)
    is_exam = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'timetable_slots'
        unique_together = ['timetable', 'venue', 'day', 'time_slot', 'week_number']
        ordering = ['day', 'time_slot']
        indexes = [
            models.Index(fields=['timetable', 'unit']),
            models.Index(fields=['timetable', 'lecturer', 'day']),
            models.Index(fields=['lecturer', 'day', 'week_number']),
            models.Index(fields=['venue', 'day', 'time_slot']),
            models.Index(fields=['week_number']),
        ]
        
    def __str__(self) -> str:
        return f"{self.unit.code} - {self.day} {self.time_slot}"


class SchoolEvent(models.Model):
    EVENT_TYPES = (
        ('conference', 'Conference'),
        ('workshop', 'Workshop'),
        ('meeting', 'Meeting'),
        ('exam', 'Special Exam'),
        ('ceremony', 'Ceremony'),
        ('maintenance', 'Venue Maintenance'),
    )
    
    STATUS_CHOICES = (
        ('scheduled', 'Scheduled'),
        ('ongoing', 'Ongoing'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    )
    
    event_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    title = models.CharField(max_length=200)
    event_type = models.CharField(max_length=20, choices=EVENT_TYPES)
    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name='events')
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='events')
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True, related_name='events')
    start_datetime = models.DateTimeField(db_index=True)
    end_datetime = models.DateTimeField()
    organizer = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'school_events'
        indexes = [
            models.Index(fields=['school', 'start_datetime']),
            models.Index(fields=['department']),
            models.Index(fields=['venue', 'start_datetime']),
            models.Index(fields=['status']),
        ]
        
    def __str__(self) -> str:
        return self.title


class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('timetable_update', 'Timetable Update'),
        ('class_reminder', 'Class Reminder'),
        ('venue_change', 'Venue Change'),
        ('exam_reminder', 'Exam Reminder'),
        ('system_alert', 'System Alert'),
        ('morning_reminder', 'Morning Reminder'),
        ('venue_conflict', 'Venue Conflict'),
    )
    
    CHANNELS = (
        ('sms', 'SMS'),
        ('email', 'Email'),
        ('push', 'Push Notification'),
        ('all', 'All Channels'),
    )
    
    PRIORITY_CHOICES = (
        ('normal', 'Normal'),
        ('important', 'Important'),
        ('urgent', 'Urgent'),
    )
    
    notification_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications', db_index=True)
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    channel = models.CharField(max_length=10, choices=CHANNELS, default='email')
    title = models.CharField(max_length=200)
    message = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='normal')
    data = models.JSONField(default=dict)
    sent_via_sms = models.BooleanField(default=False)
    sent_via_email = models.BooleanField(default=False)
    read = models.BooleanField(default=False, db_index=True)
    important = models.BooleanField(default=False)
    scheduled_for = models.DateTimeField(db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'read']),
            models.Index(fields=['user', '-created_at']),
            models.Index(fields=['notification_type', 'read']),
        ]
        
    def __str__(self) -> str:
        return f"{self.get_notification_type_display()} - {self.user.email}"


class NotificationPreference(models.Model):
    preference_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='notification_preferences')
    email_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=False)
    push_notifications = models.BooleanField(default=True)
    morning_reminder = models.BooleanField(default=True)
    pre_class_reminder = models.BooleanField(default=True)
    venue_change_alerts = models.BooleanField(default=True)
    timetable_update_alerts = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'notification_preferences'
        
    def __str__(self) -> str:
        return f"Preferences for {self.user.email}"


class SystemLog(models.Model):
    LOG_TYPES = (
        ('TIMETABLE_GENERATION', 'Timetable Generation'),
        ('CONFLICT_DETECTED', 'Conflict Detected'),
        ('CONFLICT_RESOLUTION', 'Conflict Resolution'),
        ('NOTIFICATION_SENT', 'Notification Sent'),
        ('USER_ACTION', 'User Action'),
        ('SYSTEM_ERROR', 'System Error'),
    )
    
    log_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    log_type = models.CharField(max_length=30, choices=LOG_TYPES)
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=200)
    details = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    
    class Meta:
        db_table = 'system_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['log_type', '-created_at']),
            models.Index(fields=['user', '-created_at']),
        ]
        
    def __str__(self) -> str:
        return f"{self.log_type} - {self.created_at}"


class LecturerAvailability(models.Model):
    DAYS = (
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
    )
    lecturer_availability_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.CharField(max_length=10, choices=DAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_preferred = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'lecturer_availabilities'
        unique_together = ['lecturer', 'day_of_week', 'start_time']
        indexes = [
            models.Index(fields=['lecturer', 'day_of_week']),
        ]

    def __str__(self):
        return f"{self.lecturer} - {self.day_of_week} {self.start_time}-{self.end_time}"


class VenueAvailability(models.Model):
    DAYS = (
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
    )
    venue_availability_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    venue = models.ForeignKey(Venue, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.CharField(max_length=10, choices=DAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    is_maintenance = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'venue_availabilities'
        unique_together = ['venue', 'day_of_week', 'start_time']
        indexes = [
            models.Index(fields=['venue', 'day_of_week']),
        ]

    def __str__(self):
        return f"{self.venue} - {self.day_of_week} {self.start_time}-{self.end_time}"


class TimetableConstraint(models.Model):
    CONSTRAINT_TYPES = (
        ('hard', 'Hard Constraint'),
        ('soft', 'Soft Constraint'),
    )
    constraint_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    key = models.CharField(max_length=50, unique=True)
    value = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    constraint_type = models.CharField(max_length=10, choices=CONSTRAINT_TYPES, default='hard')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'timetable_constraints'
        indexes = [
            models.Index(fields=['key']),
        ]

    def __str__(self):
        return f"{self.key} = {self.value}"


class Material(models.Model):
    MATERIAL_TYPES = (
        ('slides', 'Presentation Slides'),
        ('notes', 'Lecture Notes'),
        ('assignment', 'Assignment'),
        ('reading', 'Reading Material'),
        ('video', 'Video'),
    )
    material_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='materials')
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE, related_name='materials')
    title = models.CharField(max_length=200)
    material_type = models.CharField(max_length=20, choices=MATERIAL_TYPES)
    description = models.TextField(blank=True, null=True)
    file_url = models.URLField(max_length=500)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'materials'
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['unit']),
            models.Index(fields=['lecturer']),
        ]

    def __str__(self):
        return f"{self.title} ({self.unit.code})"


class Grade(models.Model):
    grade_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    student_unit = models.ForeignKey(StudentUnit, on_delete=models.CASCADE, related_name='grades')
    cat1 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cat2 = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    exam = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    total = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    grade = models.CharField(max_length=2, blank=True, null=True)
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'grades'
        unique_together = ['student_unit']
        indexes = [
            models.Index(fields=['student_unit']),
        ]

    def __str__(self):
        return f"{self.student_unit} - Grade: {self.grade}"

    def save(self, *args, **kwargs):
        if self.cat1 is not None and self.cat2 is not None and self.exam is not None:
            self.total = (self.cat1 or 0) + (self.cat2 or 0) + (self.exam or 0)
            if self.total >= 70:
                self.grade = 'A'
            elif self.total >= 60:
                self.grade = 'B'
            elif self.total >= 50:
                self.grade = 'C'
            elif self.total >= 40:
                self.grade = 'D'
            else:
                self.grade = 'F'
        super().save(*args, **kwargs)


class Attendance(models.Model):
    STATUS_CHOICES = (
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('late', 'Late'),
        ('excused', 'Excused'),
    )
    attendance_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    student_unit = models.ForeignKey(StudentUnit, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    remark = models.CharField(max_length=255, blank=True, null=True)
    marked_by = models.ForeignKey(Lecturer, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'attendances'
        unique_together = ['student_unit', 'date']
        indexes = [
            models.Index(fields=['student_unit']),
            models.Index(fields=['date']),
        ]

    def __str__(self):
        return f"{self.student_unit} - {self.date} - {self.status}"


class Exam(models.Model):
    EXAM_TYPES = (
        ('cat1', 'CAT 1'),
        ('cat2', 'CAT 2'),
        ('final', 'Final Exam'),
    )
    exam_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name='exams')
    exam_type = models.CharField(max_length=10, choices=EXAM_TYPES)
    date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True)
    duration_minutes = models.IntegerField(default=120)
    seat_number = models.CharField(max_length=20, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'exams'
        ordering = ['date', 'start_time']
        indexes = [
            models.Index(fields=['unit']),
            models.Index(fields=['date']),
        ]

    def __str__(self):
        return f"{self.get_exam_type_display()} - {self.unit.code} ({self.date})"


class Notice(models.Model):
    NOTICE_TYPES = (
        ('general', 'General'),
        ('exam', 'Exam'),
        ('holiday', 'Holiday'),
        ('meeting', 'Meeting'),
        ('maintenance', 'Maintenance'),
    )
    notice_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    title = models.CharField(max_length=200)
    content = models.TextField()
    notice_type = models.CharField(max_length=20, choices=NOTICE_TYPES, default='general')
    important = models.BooleanField(default=False, db_index=True)
    target_roles = models.JSONField(default=list)
    created_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'notices'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['important']),
        ]

    def __str__(self):
        return self.title