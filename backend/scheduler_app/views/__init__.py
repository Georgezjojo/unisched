# backend/scheduler_app/views/__init__.py

"""
Views package for the scheduler_app.
Exposes all view functions and classes for easy import.
"""

# Authentication views
from .auth_views import (
    login_view,
    register_view,
    profile_view,
    update_profile_view,
    change_password_view,
    logout_view,
)

# Notification views (includes NotificationPreferenceView)
from .notifications import (
    NotificationListView,
    NotificationDetailView,
    MarkAsReadView,
    UnreadCountView,
    NotificationPreferenceView,      # this is the full version
    SendNotificationView,
    SendBulkNotificationView,
    SendTestNotificationView,
    ScheduleNotificationView,
    ScheduledNotificationListView,
    NotificationStatusView,
)

# Dashboard & stats views
from .dashboard_views import (
    DashboardStatsView,
    UpcomingEventsView,
    HODWorkloadView,
    HODTimetableRequestsView,
    HODTimetableOverviewView,
)

# Lecturer views
from .lecturer_views import (
    LecturerUnitsView,
    LecturerScheduleView,
    LecturerStudentsView,
    LecturerAttendanceView,
    LecturerMaterialsView,
    LecturerChangeRequestsView,
    LecturerAvailabilityView,
    LecturersListView,                     # new: list all lecturers
)

# HOD views
from .hod_views import (
    HODWorkloadView,                  # already imported above, but kept for clarity
    HODTimetableRequestsView,
    HODTimetableOverviewView,
    HODActivitiesView,                # new: activities for HOD
)

# Announcements – note: file is named announcement.py (singular)
from .announcement import (
    AnnouncementListCreateView,
)

# Help & contact
from .help_views import (
    ContactAPIView,
)

# Profile update
from .profile_views import (
    ProfileUpdateView,
)

# Dean views
from .dean_views import (
    DeanDashboardView,
    DeanSchoolOverviewView,
    DeanDepartmentsView,
    DeanTimetablesView,
    DeanReportsView,
)

# ===== NEW STUDENT DATA VIEWS =====
from .materials import (
    materials_list,
)

from .grades import (
    student_grades,
)

from .attendance import (
    student_attendance,
)

from .exams import (
    student_exams,
)

from .notices import (
    notices_list,
)

# ===== NEW VIEWS FOR STUDENTS & LECTURERS LISTS =====
from .student_views import (
    StudentsListView,                 # list all students
)

# ===== NEW VIEWS FOR EVENTS, SYSTEM LOGS =====
from .events import (
    EventsListView,
)

from .system_logs import (
    SystemLogsListView,
)

# ===== NEWLY ADDED VIEWS FOR GROUPS, AVAILABILITY, CONSTRAINTS =====
from .student_groups import (
    StudentGroupListView,
    StudentGroupDetailView,
)

from .unit_groups import (
    UnitGroupListView,
    UnitGroupDetailView,
)

from .availability import (
    LecturerAvailabilityListView,
    LecturerAvailabilityDetailView,
    VenueAvailabilityListView,
    VenueAvailabilityDetailView,
)

from .constraints import (
    TimetableConstraintListView,
    TimetableConstraintDetailView,
)

# ===== ADDITIONAL VIEWS (if you have them) =====
# from .timetables import ...
# from .venues import ...
# from .reports import ...

__all__ = [
    # Auth
    'login_view',
    'register_view',
    'profile_view',
    'update_profile_view',
    'change_password_view',
    'logout_view',

    # Notifications
    'NotificationListView',
    'NotificationDetailView',
    'MarkAsReadView',
    'UnreadCountView',
    'NotificationPreferenceView',
    'SendNotificationView',
    'SendBulkNotificationView',
    'SendTestNotificationView',
    'ScheduleNotificationView',
    'ScheduledNotificationListView',
    'NotificationStatusView',

    # Dashboard
    'DashboardStatsView',
    'UpcomingEventsView',
    'HODWorkloadView',
    'HODTimetableRequestsView',
    'HODTimetableOverviewView',

    # Lecturer
    'LecturerUnitsView',
    'LecturerScheduleView',
    'LecturerStudentsView',
    'LecturerAttendanceView',
    'LecturerMaterialsView',
    'LecturerChangeRequestsView',
    'LecturerAvailabilityView',
    'LecturersListView',                     # added

    # HOD
    'HODActivitiesView',                     # added

    # Announcements & preferences
    'AnnouncementListCreateView',

    # Help
    'ContactAPIView',

    # Profile
    'ProfileUpdateView',

    # Dean
    'DeanDashboardView',
    'DeanSchoolOverviewView',
    'DeanDepartmentsView',
    'DeanTimetablesView',
    'DeanReportsView',

    # Student data
    'materials_list',
    'student_grades',
    'student_attendance',
    'student_exams',
    'notices_list',

    # Student & lecturer lists
    'StudentsListView',                      # added

    # Events & logs
    'EventsListView',                        # added
    'SystemLogsListView',                    # added

    # Newly added
    'StudentGroupListView',
    'StudentGroupDetailView',
    'UnitGroupListView',
    'UnitGroupDetailView',
    'LecturerAvailabilityListView',
    'LecturerAvailabilityDetailView',
    'VenueAvailabilityListView',
    'VenueAvailabilityDetailView',
    'TimetableConstraintListView',
    'TimetableConstraintDetailView',
]