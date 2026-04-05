# backend/scheduler_app/urls/deans.py
from django.urls import path
from scheduler_app.views.dean_views import (
    DeanDashboardView,
    DeanSchoolOverviewView,
    DeanDepartmentsView,
    DeanTimetablesView,
    DeanReportsView,
    DeanStudentsView,
    DeanLecturersView,
    DeanUnitsView,
    DeanGradesView,
    DeanTimetableRequestsView,
    DeanFullTimetableView,
)

urlpatterns = [
    # Original endpoints
    path('dashboard/', DeanDashboardView.as_view(), name='dean_dashboard'),
    path('school-overview/', DeanSchoolOverviewView.as_view(), name='dean_school_overview'),
    path('departments/', DeanDepartmentsView.as_view(), name='dean_departments'),
    path('timetables/', DeanTimetablesView.as_view(), name='dean_timetables'),
    path('reports/', DeanReportsView.as_view(), name='dean_reports'),

    # New endpoints for detailed data
    path('students/', DeanStudentsView.as_view(), name='dean_students'),
    path('lecturers/', DeanLecturersView.as_view(), name='dean_lecturers'),
    path('units/', DeanUnitsView.as_view(), name='dean_units'),
    path('grades/', DeanGradesView.as_view(), name='dean_grades'),
    path('timetable-requests/', DeanTimetableRequestsView.as_view(), name='dean_timetable_requests'),
    path('timetable/', DeanFullTimetableView.as_view(), name='dean_full_timetable'),
]