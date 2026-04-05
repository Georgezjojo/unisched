# backend/scheduler_app/urls/university_timetabler.py
from django.urls import path
from scheduler_app.views.university_timetabler_views import (
    UniversityTimetablerDashboardView,
    UniversityTimetablerSchoolsView,
    UniversityTimetablerDepartmentsView,
    UniversityTimetablerTimetablesView,
    UniversityTimetablerRequestsView,
    UniversityTimetablerConflictsView,
    UniversityTimetablerCheckVenueConflictsView,
    UniversityTimetablerVenuesView,
    UniversityTimetablerResolveConflictView,
)

urlpatterns = [
    # Dashboard & overview
    path('dashboard/', UniversityTimetablerDashboardView.as_view(), name='university_timetabler_dashboard'),

    # Data endpoints
    path('schools/', UniversityTimetablerSchoolsView.as_view(), name='university_timetabler_schools'),
    path('departments/', UniversityTimetablerDepartmentsView.as_view(), name='university_timetabler_departments'),
    path('timetables/', UniversityTimetablerTimetablesView.as_view(), name='university_timetabler_timetables'),
    path('requests/', UniversityTimetablerRequestsView.as_view(), name='university_timetabler_requests'),

    # Conflict management
    path('conflicts/', UniversityTimetablerConflictsView.as_view(), name='university_timetabler_conflicts'),
    path('check-conflicts/', UniversityTimetablerCheckVenueConflictsView.as_view(), name='university_timetabler_check_conflicts'),
    path('resolve-conflict/<int:conflict_id>/', UniversityTimetablerResolveConflictView.as_view(), name='university_timetabler_resolve_conflict'),

    # Venues (for conflict resolution)
    path('venues/', UniversityTimetablerVenuesView.as_view(), name='university_timetabler_venues'),
]