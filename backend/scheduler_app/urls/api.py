# backend/scheduler_app/urls/api.py
from django.urls import path, include
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

# Legacy wrappers (keep for compatibility, but we now use includes)
from scheduler_app.views.api import (
    LoginAPIView,
    RegisterAPIView,
    TokenVerifyView,
    UserProfileView,
    NotificationUnreadCountView,
)

# New modular views
from scheduler_app.views.dashboard_views import (
    DashboardStatsView,
    UpcomingEventsView,
)
from scheduler_app.views.announcement import AnnouncementListCreateView
from scheduler_app.views.notification_preferences import NotificationPreferenceView
from scheduler_app.views.student_views import StudentMaterialsView

# NEW: import the UnitStudentsView
from scheduler_app.views.units import UnitStudentsView

# Models for the placeholder activity view
from scheduler_app.models import Department, School, Lecturer, Student, Timetable, TimetableSlot


class ActivitiesView(APIView):
    """
    Placeholder for dashboard activities feed.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = [
            {'timestamp': '2025-03-18T10:00:00Z', 'user': 'System', 'action': 'New user registered', 'type': 'user'},
            {'timestamp': '2025-03-18T09:00:00Z', 'user': 'Dr. Smith', 'action': 'Updated availability', 'type': 'lecturer'},
        ]
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


urlpatterns = [
    # Authentication
    path('auth/', include('scheduler_app.urls.auth')),

    # User endpoints
    path('users/', include('scheduler_app.urls.users')),

    # Notifications
    path('notifications/', include('scheduler_app.urls.notifications')),

    # Reports
    path('reports/', include('scheduler_app.urls.reports')),

    # Departments and Courses
    path('departments/', include('scheduler_app.urls.departments')),
    path('courses/', include('scheduler_app.urls.courses')),

    # Role‑specific endpoints
    path('student/', include('scheduler_app.urls.student')),
    path('lecturer/', include('scheduler_app.urls.lecturer')),
    path('hod/', include('scheduler_app.urls.hod')),
    path('deans/', include('scheduler_app.urls.deans')),
    path('university-timetabler/', include('scheduler_app.urls.university_timetabler')),

    # Generic lists of all lecturers/students
    path('lecturers/', include('scheduler_app.urls.lecturers')),
    path('students/', include('scheduler_app.urls.students')),

    # Notices
    path('notices/', include('scheduler_app.urls.notices')),

    # Events
    path('events/', include('scheduler_app.urls.events')),

    # System logs
    path('system-logs/', include('scheduler_app.urls.system_logs')),

    # HOD activities
    path('hod/activities/', include('scheduler_app.urls.hod_activities')),

    # Unit students (for lecturer attendance)
    path('units/<int:pk>/students/', UnitStudentsView.as_view(), name='unit-students'),

    # Generic dashboard endpoints
    path('dashboard/stats/', DashboardStatsView.as_view(), name='dashboard_stats'),
    path('dashboard/activities/', ActivitiesView.as_view(), name='dashboard_activities'),
    path('dashboard/upcoming-events/', UpcomingEventsView.as_view(), name='upcoming_events'),

    # Announcements
    path('announcements/', AnnouncementListCreateView.as_view(), name='announcements'),

    # Notification preferences
    path('notification-preferences/', NotificationPreferenceView.as_view(), name='notification_preferences'),

    # Direct materials endpoint for student materials
    path('materials/', StudentMaterialsView.as_view(), name='materials_list'),
]