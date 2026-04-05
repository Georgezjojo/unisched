# backend/scheduler_app/urls/hod.py
from django.urls import path
from scheduler_app.views.hod_views import (
    HODWorkloadView,
    HODTimetableRequestsView,
    HODTimetableOverviewView,
    HODStudentsView,
    HODLecturersView,
    HODUnitsView,
    HODGradesView,
    HODTimetableView,
    HODActivitiesView,  # new import
)

urlpatterns = [
    # Activities (recent activity feed)
    path('activities/', HODActivitiesView.as_view(), name='hod_activities'),

    # Workload & overview
    path('workload/', HODWorkloadView.as_view(), name='hod_workload'),
    path('timetable-overview/', HODTimetableOverviewView.as_view(), name='hod_timetable_overview'),

    # Requests (GET list, POST create)
    path('timetable-requests/', HODTimetableRequestsView.as_view(), name='hod_timetable_requests'),

    # Data endpoints for dashboard tables
    path('students/', HODStudentsView.as_view(), name='hod_students'),
    path('lecturers/', HODLecturersView.as_view(), name='hod_lecturers'),
    path('units/', HODUnitsView.as_view(), name='hod_units'),
    path('grades/', HODGradesView.as_view(), name='hod_grades'),
    path('timetable/', HODTimetableView.as_view(), name='hod_timetable'),
]