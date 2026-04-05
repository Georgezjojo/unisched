# scheduler_app/serializers.py
from rest_framework import serializers
from django.contrib.auth.hashers import make_password
from django.contrib.auth import get_user_model
from typing import Optional, Any, Dict
import os

# Import all models explicitly
from .models import (
    CustomUser, School, Department, Course, Unit, Lecturer,
    LecturerUnit, Venue, Student, StudentUnit, Timetable,
    TimetableSlot, SchoolEvent, Notification, NotificationPreference,
    SystemLog,
    # New models
    StudentGroup,
    UnitGroup,
    LecturerAvailability,
    VenueAvailability,
    TimetableConstraint,
    Material,
    Grade,
    Attendance,
    Exam,
    Notice,
    LecturerDepartment,
)

User = get_user_model()


class CustomUserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})
    full_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = CustomUser
        fields = ['id', 'username', 'email', 'password', 'first_name',
                  'last_name', 'role', 'phone_number', 'profile_picture',
                  'is_verified', 'date_joined', 'user_id', 'full_name']
        read_only_fields = ['id', 'user_id', 'date_joined']
        extra_kwargs = {
            'password': {'write_only': True}
        }

    def get_full_name(self, obj):
        return obj.get_full_name()

    def create(self, validated_data: Dict[str, Any]) -> CustomUser:
        validated_data['password'] = make_password(validated_data['password'])
        return super().create(validated_data)


class SchoolSerializer(serializers.ModelSerializer):
    # Remove dean_name, add nested dean
    dean = CustomUserSerializer(read_only=True)

    class Meta:
        model = School
        fields = '__all__'


class DepartmentSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source='school.name', read_only=True)
    # Remove hod_name, add nested hod
    hod = CustomUserSerializer(read_only=True)

    class Meta:
        model = Department
        fields = '__all__'


class CourseSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = Course
        fields = '__all__'


class UnitSerializer(serializers.ModelSerializer):
    course_name = serializers.CharField(source='course.name', read_only=True)
    course_code = serializers.CharField(source='course.code', read_only=True)

    class Meta:
        model = Unit
        fields = '__all__'


# ---------- NEW: Serializer for LecturerDepartment (intermediate model) ----------
class LecturerDepartmentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.name', read_only=True)
    department_code = serializers.CharField(source='department.code', read_only=True)

    class Meta:
        model = LecturerDepartment
        fields = ['lecturer_department_id', 'department', 'department_name', 'department_code', 'is_primary', 'assigned_at']
        read_only_fields = ['lecturer_department_id', 'assigned_at']


class LecturerSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all())
    departments = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Department.objects.all(),
        required=False,
        help_text="List of department IDs this lecturer belongs to."
    )
    primary_department = serializers.IntegerField(
        write_only=True,
        required=False,
        help_text="ID of the primary department (must be one of the departments list)."
    )
    departments_detail = LecturerDepartmentSerializer(
        source='department_assignments',
        many=True,
        read_only=True
    )
    email = serializers.EmailField(source='user.email', read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = Lecturer
        fields = '__all__'
        extra_kwargs = {
            'user': {'write_only': False}
        }

    def get_full_name(self, obj):
        return obj.user.get_full_name() if obj.user else ''

    def validate(self, attrs):
        departments = attrs.get('departments', [])
        primary = attrs.get('primary_department')
        if primary is not None:
            if not departments:
                raise serializers.ValidationError(
                    {"primary_department": "Cannot set primary department without providing departments list."}
                )
            if primary not in [dept.id for dept in departments]:
                raise serializers.ValidationError(
                    {"primary_department": "Primary department must be one of the departments."}
                )
        return attrs

    def create(self, validated_data):
        departments = validated_data.pop('departments', [])
        primary_dept_id = validated_data.pop('primary_department', None)
        lecturer = Lecturer.objects.create(**validated_data)
        for dept in departments:
            is_primary = (dept.id == primary_dept_id) if primary_dept_id else False
            LecturerDepartment.objects.create(
                lecturer=lecturer,
                department=dept,
                is_primary=is_primary
            )
        return lecturer

    def update(self, instance, validated_data):
        departments = validated_data.pop('departments', None)
        primary_dept_id = validated_data.pop('primary_department', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if departments is not None:
            instance.department_assignments.all().delete()
            for dept in departments:
                is_primary = (dept.id == primary_dept_id) if primary_dept_id else False
                LecturerDepartment.objects.create(
                    lecturer=instance,
                    department=dept,
                    is_primary=is_primary
                )
        return instance


class DeanSerializer(serializers.ModelSerializer):
    user = CustomUserSerializer(read_only=True)
    school = serializers.PrimaryKeyRelatedField(queryset=School.objects.all())
    school_name = serializers.CharField(source='school.name', read_only=True)

    class Meta:
        model = CustomUser
        fields = ['user', 'school', 'school_name']


class LecturerUnitSerializer(serializers.ModelSerializer):
    lecturer_name = serializers.SerializerMethodField()
    unit_name = serializers.CharField(source='unit.name', read_only=True)

    class Meta:
        model = LecturerUnit
        fields = '__all__'

    def get_lecturer_name(self, obj: LecturerUnit) -> str:
        return obj.lecturer.user.get_full_name() if obj.lecturer and obj.lecturer.user else str(obj.lecturer)


class VenueSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source='school.name', read_only=True)

    class Meta:
        model = Venue
        fields = '__all__'


class StudentSerializer(serializers.ModelSerializer):
    user = serializers.PrimaryKeyRelatedField(queryset=CustomUser.objects.all())
    course_name = serializers.CharField(source='course.name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = Student
        fields = '__all__'
        extra_kwargs = {
            'user': {'write_only': False}
        }

    def get_full_name(self, obj):
        return obj.user.get_full_name() if obj.user else ''


class StudentUnitSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    unit_name = serializers.CharField(source='unit.name', read_only=True)

    class Meta:
        model = StudentUnit
        fields = '__all__'

    def get_student_name(self, obj: StudentUnit) -> str:
        return obj.student.user.get_full_name() if obj.student and obj.student.user else str(obj.student)


class TimetableSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source='school.name', read_only=True)
    generated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Timetable
        fields = '__all__'

    def get_generated_by_name(self, obj: Timetable) -> Optional[str]:
        return obj.generated_by.get_full_name() if obj.generated_by else None


class TimetableSlotSerializer(serializers.ModelSerializer):
    unit_name = serializers.CharField(source='unit.name', read_only=True)
    unit_code = serializers.CharField(source='unit.code', read_only=True)
    lecturer_name = serializers.SerializerMethodField()
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    day_display = serializers.CharField(source='get_day_display', read_only=True)
    time_slot_display = serializers.CharField(source='get_time_slot_display', read_only=True)

    class Meta:
        model = TimetableSlot
        fields = '__all__'

    def get_lecturer_name(self, obj: TimetableSlot) -> str:
        return obj.lecturer.user.get_full_name() if obj.lecturer and obj.lecturer.user else str(obj.lecturer)


class SchoolEventSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source='school.name', read_only=True)
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True, default=None)  # added
    organizer_name = serializers.SerializerMethodField()
    event_type_display = serializers.CharField(source='get_event_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = SchoolEvent
        fields = '__all__'

    def get_organizer_name(self, obj: SchoolEvent) -> Optional[str]:
        return obj.organizer.get_full_name() if obj.organizer else None


class NotificationSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)
    channel_display = serializers.CharField(source='get_channel_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)

    class Meta:
        model = Notification
        fields = '__all__'

    def get_user_name(self, obj: Notification) -> str:
        return obj.user.get_full_name() if obj.user else str(obj.user)


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = '__all__'


class SystemLogSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    log_type_display = serializers.CharField(source='get_log_type_display', read_only=True)

    class Meta:
        model = SystemLog
        fields = '__all__'

    def get_user_name(self, obj: SystemLog) -> Optional[str]:
        return obj.user.get_full_name() if obj.user else None


# ==================== NEW MODEL SERIALIZERS ====================

class StudentGroupSerializer(serializers.ModelSerializer):
    course_name = serializers.CharField(source='course.name', read_only=True)

    class Meta:
        model = StudentGroup
        fields = '__all__'


class UnitGroupSerializer(serializers.ModelSerializer):
    unit_code = serializers.CharField(source='unit.code', read_only=True)
    group_name = serializers.CharField(source='group.name', read_only=True)

    class Meta:
        model = UnitGroup
        fields = '__all__'


class LecturerAvailabilitySerializer(serializers.ModelSerializer):
    lecturer_name = serializers.SerializerMethodField()
    day_display = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model = LecturerAvailability
        fields = '__all__'

    def get_lecturer_name(self, obj):
        return obj.lecturer.user.get_full_name() if obj.lecturer and obj.lecturer.user else str(obj.lecturer)


class VenueAvailabilitySerializer(serializers.ModelSerializer):
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    day_display = serializers.CharField(source='get_day_of_week_display', read_only=True)

    class Meta:
        model = VenueAvailability
        fields = '__all__'


class TimetableConstraintSerializer(serializers.ModelSerializer):
    constraint_type_display = serializers.CharField(source='get_constraint_type_display', read_only=True)

    class Meta:
        model = TimetableConstraint
        fields = '__all__'


class MaterialSerializer(serializers.ModelSerializer):
    unit_code = serializers.CharField(source='unit.code', read_only=True)
    lecturer_name = serializers.SerializerMethodField()
    material_type_display = serializers.CharField(source='get_material_type_display', read_only=True)

    class Meta:
        model = Material
        fields = '__all__'

    def get_lecturer_name(self, obj):
        return obj.lecturer.user.get_full_name() if obj.lecturer and obj.lecturer.user else str(obj.lecturer)


class GradeSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    unit_code = serializers.CharField(source='student_unit.unit.code', read_only=True)

    class Meta:
        model = Grade
        fields = '__all__'

    def get_student_name(self, obj):
        return obj.student_unit.student.user.get_full_name() if obj.student_unit and obj.student_unit.student else ''


class AttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.SerializerMethodField()
    unit_code = serializers.CharField(source='student_unit.unit.code', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Attendance
        fields = '__all__'

    def get_student_name(self, obj):
        return obj.student_unit.student.user.get_full_name() if obj.student_unit and obj.student_unit.student else ''


class ExamSerializer(serializers.ModelSerializer):
    unit_code = serializers.CharField(source='unit.code', read_only=True)
    venue_name = serializers.CharField(source='venue.name', read_only=True)
    exam_type_display = serializers.CharField(source='get_exam_type_display', read_only=True)

    class Meta:
        model = Exam
        fields = '__all__'


class NoticeSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()
    notice_type_display = serializers.CharField(source='get_notice_type_display', read_only=True)

    class Meta:
        model = Notice
        fields = '__all__'

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name() if obj.created_by else None


# ==================== EXISTING SERIALIZERS ====================

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={'input_type': 'password'})


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    first_name = serializers.CharField(max_length=30)
    last_name = serializers.CharField(max_length=30)
    role = serializers.ChoiceField(choices=[
        ('student', 'Student'),
        ('lecturer', 'Lecturer'),
        ('hod', 'Head of Department'),
        ('dean', 'Dean'),
        ('university_timetabler', 'University Timetabler'),
        ('admin', 'Administrator')
    ])
    phone_number = serializers.CharField(max_length=15, required=False, allow_blank=True)
    admission_number = serializers.CharField(max_length=50, required=False)
    year_of_study = serializers.IntegerField(min_value=1, max_value=6, required=False)
    course_id = serializers.IntegerField(required=False)
    school_id = serializers.IntegerField(required=False)
    department_id = serializers.IntegerField(required=False)

    def validate_email(self, value: str) -> str:
        if CustomUser.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate(self, data):
        role = data.get('role')
        if role == 'student':
            if not data.get('admission_number'):
                raise serializers.ValidationError("Admission number is required for students.")
            if not data.get('year_of_study'):
                raise serializers.ValidationError("Year of study is required for students.")
            if not data.get('course_id'):
                raise serializers.ValidationError("Course is required for students.")
        elif role in ['lecturer', 'hod', 'dean', 'university_timetabler']:
            if not data.get('school_id'):
                raise serializers.ValidationError("School is required for lecturers, HODs, deans, and university timetablers.")
        return data


class TimetableGenerationSerializer(serializers.Serializer):
    # New unified fields (preferred)
    scope_type = serializers.ChoiceField(
        choices=['university', 'school', 'department', 'course'],
        required=False,
        help_text="Type of scope for generation (university, school, department, course)."
    )
    scope_id = serializers.IntegerField(required=False, allow_null=True,
                                        help_text="ID of the scope (school/department/course), null for university.")

    # Legacy fields (deprecated, but kept for backward compatibility)
    school_id = serializers.IntegerField(required=False, allow_null=True)
    department_id = serializers.IntegerField(required=False, allow_null=True)
    course_id = serializers.IntegerField(required=False, allow_null=True)

    academic_year = serializers.IntegerField(help_text="Start year of academic year (e.g., 2025 for 2025/2026)")
    semester = serializers.IntegerField(min_value=1, max_value=3)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    algorithm = serializers.ChoiceField(choices=['genetic', 'constraint', 'hybrid', 'manual'], required=True)
    consider_existing = serializers.BooleanField(required=False, default=True)
    generate_from_scratch = serializers.BooleanField(required=False, default=False)
    hard_constraints = serializers.DictField(required=False, default=dict)
    soft_constraints = serializers.DictField(required=False, default=dict)
    special = serializers.DictField(required=False, default=dict)
    algorithm_params = serializers.DictField(required=False, default=dict)

    def validate(self, attrs):
        # Determine which set of fields is provided
        has_new = 'scope_type' in attrs
        has_legacy = any(attrs.get(f) for f in ['school_id', 'department_id', 'course_id'])

        if not has_new and not has_legacy:
            raise serializers.ValidationError(
                "Either 'scope_type' + 'scope_id' or one of 'school_id', 'department_id', 'course_id' must be provided."
            )

        if has_new and has_legacy:
            # If both are provided, reject (to avoid ambiguity)
            raise serializers.ValidationError(
                "Cannot provide both 'scope_type'/'scope_id' and legacy scope fields. Use only one method."
            )

        if has_new:
            scope_type = attrs['scope_type']
            scope_id = attrs.get('scope_id')

            if scope_type == 'university':
                if scope_id is not None:
                    raise serializers.ValidationError(
                        "scope_id must be null when scope_type is 'university'."
                    )
            else:
                if scope_id is None:
                    raise serializers.ValidationError(
                        f"scope_id is required when scope_type is '{scope_type}'."
                    )
        else:
            # Legacy validation: at least one of the legacy fields must be present
            if not (attrs.get('school_id') or attrs.get('department_id') or attrs.get('course_id')):
                raise serializers.ValidationError(
                    "At least one of school_id, department_id, or course_id must be provided."
                )

        # Date validation
        if attrs['start_date'] > attrs['end_date']:
            raise serializers.ValidationError("Start date must be before or equal to end date.")

        return attrs


class NotificationSendSerializer(serializers.Serializer):
    user_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        allow_empty=True,
        default=list,
        help_text="List of specific user IDs to notify (optional if target_role is used)."
    )
    notification_type = serializers.ChoiceField(
        choices=[
            ('timetable_update', 'Timetable Update'),
            ('class_reminder', 'Class Reminder'),
            ('venue_change', 'Venue Change'),
            ('exam_reminder', 'Exam Reminder'),
            ('system_alert', 'System Alert'),
            ('morning_reminder', 'Morning Reminder'),
            ('venue_conflict', 'Venue Conflict'),
        ]
    )
    channel = serializers.ChoiceField(
        choices=[
            ('sms', 'SMS'),
            ('email', 'Email'),
            ('push', 'Push Notification'),
            ('all', 'All Channels'),
        ]
    )
    title = serializers.CharField(max_length=200)
    message = serializers.CharField()
    data = serializers.DictField(required=False, default=dict)
    target_role = serializers.ChoiceField(
        choices=[
            ('student', 'Students'),
            ('lecturer', 'Lecturers'),
            ('hod', 'Heads of Department'),
            ('dean', 'Deans'),
            ('university_timetabler', 'University Timetablers'),
            ('admin', 'Administrators'),
        ],
        required=False,
        allow_null=True,
        help_text="Send to all users with this role (optionally filtered by school/department/course)."
    )
    school_id = serializers.IntegerField(required=False, allow_null=True, help_text="Filter by school (for role‑based targeting).")
    department_id = serializers.IntegerField(required=False, allow_null=True, help_text="Filter by department (for role‑based targeting).")
    course_id = serializers.IntegerField(required=False, allow_null=True, help_text="Filter by course (for role‑based targeting, works only for students).")

    def validate(self, data):
        if not data.get('user_ids') and not data.get('target_role'):
            raise serializers.ValidationError("Either 'user_ids' or 'target_role' must be provided.")
        if data.get('target_role'):
            from .models import School, Department, Course
            if data.get('school_id') and not School.objects.filter(pk=data['school_id']).exists():
                raise serializers.ValidationError({"school_id": "School not found."})
            if data.get('department_id') and not Department.objects.filter(pk=data['department_id']).exists():
                raise serializers.ValidationError({"department_id": "Department not found."})
            if data.get('course_id') and not Course.objects.filter(pk=data['course_id']).exists():
                raise serializers.ValidationError({"course_id": "Course not found."})
        return data

    def validate_user_ids(self, value):
        if value:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            existing = User.objects.filter(pk__in=value).count()
            if existing != len(value):
                raise serializers.ValidationError("One or more user IDs do not exist.")
        return value


class UserUpdateSerializer(serializers.ModelSerializer):
    profile_picture = serializers.ImageField(required=False, allow_null=True)

    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'phone_number', 'profile_picture']
        extra_kwargs = {
            'first_name': {'required': False},
            'last_name': {'required': False},
            'phone_number': {'required': False},
        }

    def update(self, instance, validated_data):
        if 'profile_picture' in validated_data:
            if validated_data['profile_picture'] is None and instance.profile_picture:
                if instance.profile_picture.path and os.path.isfile(instance.profile_picture.path):
                    os.remove(instance.profile_picture.path)
        return super().update(instance, validated_data)