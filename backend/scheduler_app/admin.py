from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Q
from .models import (
    CustomUser,
    School,
    Department,
    Course,
    Unit,
    Lecturer,
    LecturerUnit,
    Venue,
    Student,
    StudentUnit,
    Timetable,
    TimetableSlot,
    SchoolEvent,
    Notification,
    NotificationPreference,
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
    # NEW: LecturerDepartment
    LecturerDepartment,
)

# ==================== INLINES ====================
class StudentUnitInline(admin.TabularInline):
    model = StudentUnit
    extra = 1
    fields = ('unit', 'status', 'registration_date')
    readonly_fields = ('registration_date',)

class LecturerUnitInline(admin.TabularInline):
    model = LecturerUnit
    extra = 1
    fields = ('unit', 'preference_score', 'is_primary')

class TimetableSlotInline(admin.TabularInline):
    model = TimetableSlot
    extra = 1
    fields = ('unit', 'lecturer', 'venue', 'day', 'time_slot', 'week_number', 'is_cat', 'is_exam')
    raw_id_fields = ('unit', 'lecturer', 'venue')

# NEW: Inline for LecturerDepartment to manage many‑to‑many assignments
class LecturerDepartmentInline(admin.TabularInline):
    model = LecturerDepartment
    extra = 1
    fields = ('department', 'is_primary')
    raw_id_fields = ('department',)

# ==================== MODEL ADMINS ====================
class CustomUserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'role', 'is_verified', 'is_staff', 'is_active')
    list_filter = ('role', 'is_verified', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'phone_number')
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal Info', {'fields': ('first_name', 'last_name', 'email', 'phone_number', 'profile_picture')}),
        ('Role & Verification', {'fields': ('role', 'is_verified', 'is_active', 'is_staff', 'is_superuser')}),
        ('Permissions', {'fields': ('groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'password1', 'password2', 'role'),
        }),
    )
    ordering = ('username',)

class SchoolAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'dean', 'created_at')
    search_fields = ('name', 'code')
    list_filter = ('name',)
    raw_id_fields = ('dean',)

class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'school', 'hod')
    search_fields = ('name', 'code', 'school__name')
    list_filter = ('school',)
    raw_id_fields = ('hod',)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "hod":
            # Limit the choices to users with role 'hod'
            kwargs["queryset"] = CustomUser.objects.filter(role='hod')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'department', 'level', 'duration_years')
    search_fields = ('name', 'code')
    list_filter = ('department', 'level')
    raw_id_fields = ('department',)

class UnitAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'course', 'unit_type', 'credit_hours', 'weekly_hours', 'semester')
    search_fields = ('name', 'code')
    list_filter = ('course', 'unit_type', 'semester')
    raw_id_fields = ('course',)

class LecturerAdmin(admin.ModelAdmin):
    list_display = ('user', 'get_primary_department', 'title', 'max_weekly_hours')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')
    raw_id_fields = ('user',)
    inlines = [LecturerDepartmentInline, LecturerUnitInline]

    def get_primary_department(self, obj):
        primary = obj.primary_department()
        return primary.name if primary else '-'
    get_primary_department.short_description = 'Primary Department'

class VenueAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'venue_type', 'capacity', 'school', 'is_active')
    search_fields = ('name', 'code', 'location')
    list_filter = ('venue_type', 'school', 'is_active')
    raw_id_fields = ('school',)

class StudentAdmin(admin.ModelAdmin):
    list_display = ('user', 'registration_number', 'course', 'year_of_study', 'current_semester', 'enrollment_date')
    search_fields = ('user__username', 'registration_number', 'user__first_name', 'user__last_name')
    list_filter = ('course', 'year_of_study', 'current_semester')
    raw_id_fields = ('user', 'course')
    fieldsets = (
        (None, {'fields': ('user', 'registration_number')}),
        ('Academic Info', {'fields': ('course', 'year_of_study', 'current_semester', 'enrollment_date')}),
    )
    inlines = [StudentUnitInline]

class TimetableAdmin(admin.ModelAdmin):
    list_display = ('name', 'school', 'semester', 'academic_year', 'status', 'generated_at')
    search_fields = ('name', 'school__name')
    list_filter = ('school', 'status', 'semester')
    raw_id_fields = ('school', 'generated_by')
    inlines = [TimetableSlotInline]

class TimetableSlotAdmin(admin.ModelAdmin):
    list_display = ('unit', 'lecturer', 'venue', 'day', 'time_slot', 'week_number', 'is_cat', 'is_exam')
    search_fields = ('unit__name', 'lecturer__user__first_name', 'venue__name')
    list_filter = ('day', 'is_cat', 'is_exam', 'week_number')
    raw_id_fields = ('timetable', 'unit', 'lecturer', 'venue')

class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'notification_type', 'channel', 'title', 'sent_at', 'read', 'priority')
    search_fields = ('user__username', 'title', 'message')
    list_filter = ('notification_type', 'channel', 'read', 'priority')
    raw_id_fields = ('user',)
    readonly_fields = ('sent_at',)

class SchoolEventAdmin(admin.ModelAdmin):
    list_display = ('title', 'event_type', 'venue', 'school', 'start_datetime', 'end_datetime', 'status')
    search_fields = ('title', 'description')
    list_filter = ('event_type', 'school', 'status')
    raw_id_fields = ('venue', 'school', 'organizer')

class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'email_notifications', 'sms_notifications', 'push_notifications')
    search_fields = ('user__username',)
    raw_id_fields = ('user',)

class SystemLogAdmin(admin.ModelAdmin):
    list_display = ('log_type', 'user', 'action', 'created_at')
    search_fields = ('log_type', 'action', 'user__username')
    list_filter = ('log_type', 'created_at')
    raw_id_fields = ('user',)
    readonly_fields = ('created_at',)

# ==================== NEW MODEL ADMINS ====================
class StudentGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'course', 'year_of_study', 'capacity')
    search_fields = ('name', 'course__name')
    list_filter = ('course', 'year_of_study')
    raw_id_fields = ('course',)

class UnitGroupAdmin(admin.ModelAdmin):
    list_display = ('unit', 'group')
    search_fields = ('unit__code', 'group__name')
    list_filter = ('group__year_of_study',)
    raw_id_fields = ('unit', 'group')

class LecturerAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('lecturer', 'day_of_week', 'start_time', 'end_time', 'is_preferred')
    search_fields = ('lecturer__user__first_name', 'lecturer__user__last_name')
    list_filter = ('day_of_week', 'is_preferred')
    raw_id_fields = ('lecturer',)

class VenueAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('venue', 'day_of_week', 'start_time', 'end_time', 'is_maintenance')
    search_fields = ('venue__name',)
    list_filter = ('day_of_week', 'is_maintenance')
    raw_id_fields = ('venue',)

class TimetableConstraintAdmin(admin.ModelAdmin):
    list_display = ('key', 'value', 'constraint_type', 'is_active')
    search_fields = ('key', 'value')
    list_filter = ('constraint_type', 'is_active')

class MaterialAdmin(admin.ModelAdmin):
    list_display = ('title', 'unit', 'lecturer', 'material_type', 'uploaded_at', 'is_active')
    search_fields = ('title', 'unit__code', 'lecturer__user__first_name')
    list_filter = ('material_type', 'is_active')
    raw_id_fields = ('unit', 'lecturer')

class GradeAdmin(admin.ModelAdmin):
    list_display = ('student_unit', 'cat1', 'cat2', 'exam', 'total', 'grade')
    search_fields = ('student_unit__student__registration_number', 'student_unit__unit__code')
    list_filter = ('grade',)
    raw_id_fields = ('student_unit',)

class AttendanceAdmin(admin.ModelAdmin):
    list_display = ('student_unit', 'date', 'status', 'marked_by')
    search_fields = ('student_unit__student__registration_number',)
    list_filter = ('status', 'date')
    raw_id_fields = ('student_unit', 'marked_by')

class ExamAdmin(admin.ModelAdmin):
    list_display = ('unit', 'exam_type', 'date', 'start_time', 'end_time', 'venue')
    list_filter = ('exam_type', 'date', 'unit__course__department__school')
    search_fields = ('unit__code', 'unit__name')
    raw_id_fields = ('unit', 'venue')

class NoticeAdmin(admin.ModelAdmin):
    list_display = ('title', 'notice_type', 'important', 'created_at', 'expires_at', 'is_active')
    search_fields = ('title', 'content')
    list_filter = ('notice_type', 'important', 'is_active')
    raw_id_fields = ('created_by',)

# NEW: Admin for LecturerDepartment (optional, but can be useful)
class LecturerDepartmentAdmin(admin.ModelAdmin):
    list_display = ('lecturer', 'department', 'is_primary', 'assigned_at')
    search_fields = ('lecturer__user__first_name', 'lecturer__user__last_name', 'department__name')
    list_filter = ('is_primary',)
    raw_id_fields = ('lecturer', 'department')
    readonly_fields = ('assigned_at',)

# ==================== REGISTRATION ====================
admin.site.register(CustomUser, CustomUserAdmin)
admin.site.register(School, SchoolAdmin)
admin.site.register(Department, DepartmentAdmin)
admin.site.register(Course, CourseAdmin)
admin.site.register(Unit, UnitAdmin)
admin.site.register(Lecturer, LecturerAdmin)
admin.site.register(LecturerUnit)
admin.site.register(Venue, VenueAdmin)
admin.site.register(Student, StudentAdmin)
admin.site.register(StudentUnit)
admin.site.register(Timetable, TimetableAdmin)
admin.site.register(TimetableSlot, TimetableSlotAdmin)
admin.site.register(SchoolEvent, SchoolEventAdmin)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(NotificationPreference, NotificationPreferenceAdmin)
admin.site.register(SystemLog, SystemLogAdmin)

# New registrations
admin.site.register(StudentGroup, StudentGroupAdmin)
admin.site.register(UnitGroup, UnitGroupAdmin)
admin.site.register(LecturerAvailability, LecturerAvailabilityAdmin)
admin.site.register(VenueAvailability, VenueAvailabilityAdmin)
admin.site.register(TimetableConstraint, TimetableConstraintAdmin)
admin.site.register(Material, MaterialAdmin)
admin.site.register(Grade, GradeAdmin)
admin.site.register(Attendance, AttendanceAdmin)
admin.site.register(Exam, ExamAdmin)
admin.site.register(Notice, NoticeAdmin)

# NEW: Register LecturerDepartment
admin.site.register(LecturerDepartment, LecturerDepartmentAdmin)