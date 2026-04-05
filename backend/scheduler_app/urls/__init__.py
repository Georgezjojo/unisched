# backend/scheduler_app/urls/__init__.py
"""
URL configurations for the scheduler_app.
Each resource has its own module (auth, users, timetables, etc.).
"""

from .api import urlpatterns

# Expose all submodules for easy imports
__all__ = [
    'auth',
    'users',
    'timetables',
    'notifications',
    'schools',
    'venues',
    'reports',
    'frontend',
    'api',
    'materials',
    'grades',
    'attendance',
    'exams',
    'notices',
    'deans',
    'lecturer',
    'lecturers',
    'student',
    'students',
    'events',
    'system_logs',
    'hod_activities',
    'urlpatterns',
]