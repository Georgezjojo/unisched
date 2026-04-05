# scheduler_app/views/frontend.py
from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.contrib.auth import logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse, HttpResponse
from django.contrib import messages
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.contrib.auth.views import PasswordResetView, PasswordResetConfirmView
from django.urls import reverse_lazy
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.core.cache import cache
import json
import uuid
from datetime import datetime, timedelta

from ..models import (
    CustomUser, School, Department, Course, Unit,
    Lecturer, LecturerUnit,
    Student, Venue, Timetable, TimetableSlot,
    Notification, NotificationPreference, SystemLog,
    StudentUnit
)

# ============== Base Views ==============

class IndexView(View):
    """Home page view"""
    template_name = 'index.html'
    
    @method_decorator(never_cache)
    def get(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        stats = cache.get('index_stats')
        if not stats:
            stats = {
                'schools_count': School.objects.count(),
                'departments_count': Department.objects.count(),
                'students_count': Student.objects.count(),
                'lecturers_count': Lecturer.objects.count(),
            }
            cache.set('index_stats', stats, 60 * 60)
        return render(request, self.template_name, stats)


class LoginPageView(View):
    """Login page view"""
    template_name = 'login.html'
    
    @method_decorator(never_cache)
    def get(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        return render(request, self.template_name)
    
    def post(self, request):
        return JsonResponse({'error': 'Please use the API endpoint for login'}, status=400)


class RegisterPageView(View):
    """Registration page view"""
    template_name = 'register.html'
    
    @method_decorator(never_cache)
    def get(self, request):
        if request.user.is_authenticated:
            return redirect('dashboard')
        schools = cache.get('all_schools')
        if not schools:
            schools = School.objects.all()
            cache.set('all_schools', schools, 60 * 60)
        return render(request, self.template_name, {'schools': schools})
    
    def post(self, request):
        return JsonResponse({'error': 'Please use the API endpoint for registration'}, status=400)


class LogoutView(View):
    """Logout view"""
    def get(self, request):
        logout(request)
        messages.success(request, 'You have been logged out successfully.')
        return redirect('index')
    
    def post(self, request):
        logout(request)
        return redirect('index')


class PasswordResetPageView(PasswordResetView):
    """Password reset page"""
    template_name = 'password_reset.html'
    email_template_name = 'emails/password_reset_email.html'
    subject_template_name = 'emails/password_reset_subject.txt'
    success_url = reverse_lazy('password_reset_done')


class PasswordResetConfirmPageView(PasswordResetConfirmView):
    """Password reset confirmation page"""
    template_name = 'password_reset_confirm.html'
    success_url = reverse_lazy('password_reset_complete')


class HealthCheckView(View):
    """Health check endpoint for monitoring"""
    def get(self, request):
        return JsonResponse({
            'status': 'healthy',
            'timestamp': timezone.now().isoformat()
        })


# ============== Dashboard Views ==============

class DashboardRedirectView(LoginRequiredMixin, View):
    """Redirect user to their role-specific dashboard."""
    def get(self, request):
        role_dashboard_map = {
            'admin': 'admin_dashboard',
            'timetable_head': 'admin_dashboard',
            'hod': 'hod_dashboard',
            'dean': 'dean_dashboard',
            'university_timetabler': 'university_timetabler_dashboard',
            'lecturer': 'lecturer_dashboard',
            'student': 'student_dashboard',
        }
        url_name = role_dashboard_map.get(request.user.role)
        if url_name:
            return redirect(url_name)
        return redirect('student_dashboard')


class AdminDashboardView(LoginRequiredMixin, View):
    """Admin dashboard view"""
    template_name = 'dashboard_admin.html'
    
    def get(self, request):
        return render(request, self.template_name)


class HODDashboardView(LoginRequiredMixin, View):
    """HOD dashboard view"""
    template_name = 'dashboard_hod.html'
    
    def get(self, request):
        department = None
        if request.user.role == 'hod':
            try:
                department = Department.objects.get(hod=request.user)
            except Department.DoesNotExist:
                pass
        return render(request, self.template_name, {'department': department})


class DeanDashboardView(LoginRequiredMixin, View):
    """Dean dashboard view"""
    template_name = 'dashboard_dean.html'
    
    def get(self, request):
        school = None
        if request.user.role == 'dean':
            try:
                school = request.user.dean_of.first()
            except:
                pass
        return render(request, self.template_name, {'school': school})


class UniversityTimetablerDashboardView(LoginRequiredMixin, View):
    """University timetabler dashboard view"""
    template_name = 'dashboard_university_timetabler.html'
    
    def get(self, request):
        if request.user.role != 'university_timetabler':
            messages.error(request, 'You do not have permission to view this page.')
            return redirect('dashboard')
        return render(request, self.template_name)


class LecturerDashboardView(LoginRequiredMixin, View):
    """Lecturer dashboard view"""
    template_name = 'dashboard_lecturer.html'
    
    def get(self, request):
        return render(request, self.template_name)


class StudentDashboardView(LoginRequiredMixin, View):
    """Student dashboard view"""
    template_name = 'dashboard_student.html'
    
    def get(self, request):
        return render(request, self.template_name)


# ============== Grades Views ==============

class GradesPageView(LoginRequiredMixin, View):
    """Page for viewing current student's grades"""
    template_name = 'grades.html'
    
    def get(self, request):
        if request.user.role != 'student':
            messages.error(request, 'Only students can access grades.')
            return redirect('dashboard')
        try:
            student = Student.objects.select_related('course').get(user=request.user)
        except Student.DoesNotExist:
            messages.error(request, 'Student profile not found.')
            return redirect('dashboard')
        return render(request, self.template_name, {'student': student})


# ============== Exams Views ==============

class ExamsPageView(LoginRequiredMixin, View):
    """Page for viewing current student's exam schedule"""
    template_name = 'exams.html'
    
    def get(self, request):
        if request.user.role != 'student':
            messages.error(request, 'Only students can view exams.')
            return redirect('dashboard')
        try:
            student = Student.objects.select_related('course').get(user=request.user)
        except Student.DoesNotExist:
            messages.error(request, 'Student profile not found.')
            return redirect('dashboard')
        return render(request, self.template_name, {'student': student})


# ============== Attendance Views ==============

class AttendancePageView(LoginRequiredMixin, View):
    """Page for viewing current student's attendance records"""
    template_name = 'attendance.html'
    
    def get(self, request):
        if request.user.role != 'student':
            messages.error(request, 'Only students can view attendance.')
            return redirect('dashboard')
        try:
            student = Student.objects.select_related('course').get(user=request.user)
        except Student.DoesNotExist:
            messages.error(request, 'Student profile not found.')
            return redirect('dashboard')
        return render(request, self.template_name, {'student': student})


# ============== Materials Views ==============

class MaterialsPageView(LoginRequiredMixin, View):
    """Page for viewing all materials (for students)"""
    template_name = 'materials.html'
    
    def get(self, request):
        if request.user.role != 'student':
            messages.error(request, 'Only students can view materials.')
            return redirect('dashboard')
        try:
            student = Student.objects.select_related('course').get(user=request.user)
        except Student.DoesNotExist:
            messages.error(request, 'Student profile not found.')
            return redirect('dashboard')
        return render(request, self.template_name, {'student': student})


# ============== Lecturer-specific Views ==============

class LecturerUnitsView(LoginRequiredMixin, View):
    """Page for lecturers to view their teaching units (My Units)"""
    template_name = 'lecturer_units.html'
    
    def get(self, request):
        if request.user.role != 'lecturer':
            messages.error(request, 'Only lecturers can access this page.')
            return redirect('dashboard')
        return render(request, self.template_name)


class LecturerMaterialsView(LoginRequiredMixin, View):
    """Page for lecturers to upload and manage teaching materials"""
    template_name = 'lecturer_materials.html'
    
    def get(self, request):
        if request.user.role != 'lecturer':
            messages.error(request, 'Only lecturers can access this page.')
            return redirect('dashboard')
        return render(request, self.template_name)


# ============== Timetable Views ==============

class TimetableView(LoginRequiredMixin, View):
    """Main timetable view for current user (role‑aware)"""
    template_name = 'timetable.html'
    
    def get(self, request):
        return render(request, self.template_name)


class GenerateTimetablePageView(LoginRequiredMixin, View):
    """Timetable generation page"""
    template_name = 'generate_timetable.html'
    
    def get(self, request):
        if request.user.role not in ['admin', 'timetable_head', 'school_timetabler', 'hod', 'dean', 'university_timetabler']:
            messages.error(request, 'You do not have permission to access this page.')
            return redirect('dashboard')
        schools = cache.get('all_schools')
        if not schools:
            schools = School.objects.all()
            cache.set('all_schools', schools, 60 * 60)
        departments = []
        if request.user.role == 'admin':
            departments = Department.objects.all()
        context = {
            'schools': schools,
            'departments': departments,
            'academic_years': ['2024/2025', '2023/2024', '2022/2023'],
            'semesters': [1, 2, 3],
        }
        return render(request, self.template_name, context)


class ViewTimetableView(LoginRequiredMixin, View):
    """View a specific timetable by ID"""
    template_name = 'view_timetable.html'
    
    def get(self, request, pk):
        timetable = get_object_or_404(Timetable, pk=pk)
        return render(request, self.template_name, {'timetable': timetable})


class MyTimetableView(LoginRequiredMixin, View):
    """View current user's personal timetable"""
    template_name = 'my_timetable.html'
    
    def get(self, request):
        return render(request, self.template_name)


class ExportTimetableView(LoginRequiredMixin, View):
    """Export timetable as PDF/Excel (placeholder)"""
    
    def get(self, request, pk):
        messages.info(request, 'Export functionality coming soon.')
        return redirect('view_timetable', pk=pk)


# ============== Calendar Views ==============

class CalendarView(LoginRequiredMixin, View):
    """Calendar view"""
    template_name = 'calendar.html'
    
    def get(self, request):
        return render(request, self.template_name)


class ICalExportView(LoginRequiredMixin, View):
    """Export timetable as iCal (placeholder)"""
    
    def get(self, request, pk):
        messages.info(request, 'Calendar export coming soon.')
        return redirect('calendar')


# ============== Notification Views ==============

class NotificationsPageView(LoginRequiredMixin, View):
    """Notifications page"""
    template_name = 'notifications.html'
    
    def get(self, request):
        return render(request, self.template_name)


class NotificationSettingsView(LoginRequiredMixin, View):
    """Notification settings page"""
    template_name = 'notification_settings.html'
    
    def get(self, request):
        return render(request, self.template_name)
    
    def post(self, request):
        return JsonResponse({'success': True})


class NotificationUnreadCountView(LoginRequiredMixin, View):
    """Get unread notification count for the current user"""
    
    def get(self, request):
        count = Notification.objects.filter(user=request.user, read=False).count()
        return JsonResponse({'count': count})


# ============== Profile Views ==============

class ProfileView(LoginRequiredMixin, View):
    """User profile page"""
    template_name = 'profile.html'
    
    def get(self, request):
        return render(request, self.template_name)


class EditProfileView(LoginRequiredMixin, View):
    """Edit profile page"""
    template_name = 'edit_profile.html'
    
    def get(self, request):
        return render(request, self.template_name)


class ChangePasswordView(LoginRequiredMixin, View):
    """Change password page"""
    template_name = 'change_password.html'
    
    def get(self, request):
        return render(request, self.template_name)


class AvatarUploadView(LoginRequiredMixin, View):
    """Upload avatar (placeholder)"""
    
    def post(self, request):
        return JsonResponse({'success': True})


# ============== Unit Views ==============

class UnitListView(LoginRequiredMixin, View):
    """List of units"""
    template_name = 'unit_list.html'
    
    def get(self, request):
        return render(request, self.template_name)


class UnitDetailView(LoginRequiredMixin, View):
    """Unit detail page"""
    template_name = 'unit_detail.html'
    
    def get(self, request, pk):
        unit = get_object_or_404(Unit.objects.select_related('course'), pk=pk)
        return render(request, self.template_name, {'unit': unit})


class UnitMaterialsView(LoginRequiredMixin, View):
    """Unit materials page"""
    template_name = 'unit_materials.html'
    
    def get(self, request, pk):
        return render(request, self.template_name, {'unit_id': pk})


class UnitAttendanceView(LoginRequiredMixin, View):
    """Unit attendance page"""
    template_name = 'unit_attendance.html'
    
    def get(self, request, pk):
        return render(request, self.template_name, {'unit_id': pk})


# ============== Lecturer Views ==============

class LecturerListView(LoginRequiredMixin, View):
    """List of lecturers"""
    template_name = 'lecturer_list.html'
    
    def get(self, request):
        return render(request, self.template_name)


class LecturerDetailView(LoginRequiredMixin, View):
    """Lecturer detail page"""
    template_name = 'lecturer_detail.html'
    
    def get(self, request, pk):
        lecturer = get_object_or_404(Lecturer.objects.select_related('user'), pk=pk)
        return render(request, self.template_name, {'lecturer': lecturer})


class LecturerAvailabilityView(LoginRequiredMixin, View):
    """Lecturer availability page"""
    template_name = 'lecturer_availability.html'
    
    def get(self, request, pk):
        return render(request, self.template_name, {'lecturer_id': pk})


# ============== Student Views ==============

class StudentListView(LoginRequiredMixin, View):
    """List of students (admin only)"""
    template_name = 'student_list.html'
    
    def get(self, request):
        if request.user.role not in ['admin', 'hod']:
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


class StudentDetailView(LoginRequiredMixin, View):
    """Student detail page"""
    template_name = 'student_detail.html'
    
    def get(self, request, pk):
        student = get_object_or_404(Student.objects.select_related('user', 'course'), pk=pk)
        return render(request, self.template_name, {'student': student})


class StudentAttendanceView(LoginRequiredMixin, View):
    """Student attendance page (for a specific student)"""
    template_name = 'student_attendance.html'
    
    def get(self, request, pk):
        student = get_object_or_404(Student.objects.select_related('user'), pk=pk)
        return render(request, self.template_name, {'student': student})


class StudentGradesView(LoginRequiredMixin, View):
    """Student grades page (for a specific student)"""
    template_name = 'student_grades.html'
    
    def get(self, request, pk):
        student = get_object_or_404(Student.objects.select_related('user'), pk=pk)
        return render(request, self.template_name, {'student': student})


# ============== Venue Views ==============

class VenueListView(LoginRequiredMixin, View):
    """List of venues"""
    template_name = 'venue_list.html'
    
    def get(self, request):
        return render(request, self.template_name)


class VenueDetailView(LoginRequiredMixin, View):
    """Venue detail page"""
    template_name = 'venue_detail.html'
    
    def get(self, request, pk):
        venue = get_object_or_404(Venue, pk=pk)
        return render(request, self.template_name, {'venue': venue})


class VenueBookingView(LoginRequiredMixin, View):
    """Venue booking page"""
    template_name = 'venue_booking.html'
    
    def get(self, request, pk):
        return render(request, self.template_name, {'venue_id': pk})


# ============== Department Views ==============

class DepartmentListView(LoginRequiredMixin, View):
    """List of departments"""
    template_name = 'department_list.html'
    
    def get(self, request):
        return render(request, self.template_name)


class DepartmentDetailView(LoginRequiredMixin, View):
    """Department detail page"""
    template_name = 'department_detail.html'
    
    def get(self, request, pk):
        department = get_object_or_404(Department.objects.select_related('school'), pk=pk)
        return render(request, self.template_name, {'department': department})


class DepartmentTimetableView(LoginRequiredMixin, View):
    """Department timetable page"""
    template_name = 'department_timetable.html'
    
    def get(self, request, pk):
        return render(request, self.template_name, {'department_id': pk})


# ============== School Views ==============

class SchoolListView(LoginRequiredMixin, View):
    """List of schools"""
    template_name = 'school_list.html'
    
    def get(self, request):
        return render(request, self.template_name)


class SchoolDetailView(LoginRequiredMixin, View):
    """School detail page"""
    template_name = 'school_detail.html'
    
    def get(self, request, pk):
        school = get_object_or_404(School, pk=pk)
        return render(request, self.template_name, {'school': school})


# ============== Course Views ==============

class CourseListView(LoginRequiredMixin, View):
    """List of courses"""
    template_name = 'course_list.html'
    
    def get(self, request):
        return render(request, self.template_name)


class CourseDetailView(LoginRequiredMixin, View):
    """Course detail page"""
    template_name = 'course_detail.html'
    
    def get(self, request, pk):
        course = get_object_or_404(Course.objects.select_related('department'), pk=pk)
        return render(request, self.template_name, {'course': course})


class CourseUnitsView(LoginRequiredMixin, View):
    """Course units page"""
    template_name = 'course_units.html'
    
    def get(self, request, pk):
        return render(request, self.template_name, {'course_id': pk})


# ============== Report Views ==============

class ReportDashboardView(LoginRequiredMixin, View):
    """Reports dashboard"""
    template_name = 'report_dashboard.html'
    
    def get(self, request):
        return render(request, self.template_name)


class AttendanceReportView(LoginRequiredMixin, View):
    """Attendance report page"""
    template_name = 'attendance_report.html'
    
    def get(self, request):
        return render(request, self.template_name)


class TimetableReportView(LoginRequiredMixin, View):
    """Timetable report page"""
    template_name = 'timetable_report.html'
    
    def get(self, request):
        return render(request, self.template_name)


class WorkloadReportView(LoginRequiredMixin, View):
    """Workload report page"""
    template_name = 'workload_report.html'
    
    def get(self, request):
        return render(request, self.template_name)


class ExportReportView(LoginRequiredMixin, View):
    """Export report as PDF/Excel (placeholder)"""
    
    def get(self, request, report_type):
        messages.info(request, f'{report_type} export coming soon.')
        return redirect('report_dashboard')


# ============== Dean-specific Views ==============

class DeanDepartmentsView(LoginRequiredMixin, View):
    """Dean's departments overview page"""
    template_name = 'dean_departments.html'
    
    def get(self, request):
        if request.user.role != 'dean':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


class DeanTimetablesView(LoginRequiredMixin, View):
    """Dean's school timetables page"""
    template_name = 'dean_timetables.html'
    
    def get(self, request):
        if request.user.role != 'dean':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


class DeanReportsView(LoginRequiredMixin, View):
    """Dean's reports page"""
    template_name = 'dean_reports.html'
    
    def get(self, request):
        if request.user.role != 'dean':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


# ============== University Timetabler-specific Views ==============

class UniversityTimetablerDepartmentsView(LoginRequiredMixin, View):
    """University timetabler's departments overview page (all departments)"""
    template_name = 'university_timetabler_departments.html'
    
    def get(self, request):
        if request.user.role != 'university_timetabler':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


class UniversityTimetablerTimetablesView(LoginRequiredMixin, View):
    """University timetabler's timetables page (all timetables)"""
    template_name = 'university_timetabler_timetables.html'
    
    def get(self, request):
        if request.user.role != 'university_timetabler':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


class UniversityTimetablerReportsView(LoginRequiredMixin, View):
    """University timetabler's reports page"""
    template_name = 'university_timetabler_reports.html'
    
    def get(self, request):
        if request.user.role != 'university_timetabler':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


# ============== Admin Views ==============

class AdminUserListView(LoginRequiredMixin, View):
    """Admin user management page"""
    template_name = 'admin_users.html'
    
    def get(self, request):
        if request.user.role != 'admin':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        context = {
            'users': CustomUser.objects.all().select_related('student', 'lecturer'),
            'roles': CustomUser.ROLE_CHOICES,
        }
        return render(request, self.template_name, context)


class AdminUserCreateView(LoginRequiredMixin, View):
    """Admin create user page"""
    template_name = 'admin_user_create.html'
    
    def get(self, request):
        if request.user.role != 'admin':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        context = {
            'schools': School.objects.all(),
            'departments': Department.objects.all(),
            'courses': Course.objects.all(),
            'roles': CustomUser.ROLE_CHOICES,
        }
        return render(request, self.template_name, context)


class AdminUserEditView(LoginRequiredMixin, View):
    """Admin edit user page"""
    template_name = 'admin_user_edit.html'
    
    def get(self, request, pk):
        if request.user.role != 'admin':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        user = get_object_or_404(CustomUser, pk=pk)
        return render(request, self.template_name, {'edit_user': user})


class AdminSystemLogsView(LoginRequiredMixin, View):
    """Admin system logs page"""
    template_name = 'admin_system_logs.html'
    
    def get(self, request):
        if request.user.role != 'admin':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        context = {
            'logs': SystemLog.objects.order_by('-created_at')[:100],
            'log_types': SystemLog.objects.values_list('log_type', flat=True).distinct(),
        }
        return render(request, self.template_name, context)


class AdminBackupView(LoginRequiredMixin, View):
    """Admin backup management page"""
    template_name = 'admin_backup.html'
    
    def get(self, request):
        if request.user.role != 'admin':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


class AdminSettingsView(LoginRequiredMixin, View):
    """Admin system settings page"""
    template_name = 'admin_settings.html'
    
    def get(self, request):
        if request.user.role != 'admin':
            messages.error(request, 'Permission denied.')
            return redirect('dashboard')
        return render(request, self.template_name)


# ============== Error Handlers ==============

def bad_request(request, exception=None):
    """400 error handler"""
    return render(request, 'errors/400.html', status=400)


def permission_denied(request, exception=None):
    """403 error handler"""
    return render(request, 'errors/403.html', status=403)


def page_not_found(request, exception=None):
    """404 error handler"""
    return render(request, 'errors/404.html', status=404)


def server_error(request):
    """500 error handler"""
    return render(request, 'errors/500.html', status=500)