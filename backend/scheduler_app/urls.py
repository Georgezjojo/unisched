from django.urls import path, include
from scheduler_app.views import units as unit_views
from scheduler_app.views import (
    dashboard_views,
    lecturer_views,
    hod_views,
    dean_views,
    announcement,
    notification_preferences,
    student_views,
    api,
    university_timetabler_views,
)

urlpatterns = [
    # Dashboard & stats
    path('dashboard/stats/', dashboard_views.DashboardStatsView.as_view(), name='dashboard-stats'),
    path('dashboard/activities/', api.ActivitiesView.as_view(), name='dashboard-activities'),
    path('dashboard/upcoming-events/', dashboard_views.UpcomingEventsView.as_view(), name='upcoming-events'),

    # HOD endpoints
    path('hod/workload/', hod_views.HODWorkloadView.as_view(), name='hod-workload'),
    path('hod/timetable-requests/', hod_views.HODTimetableRequestsView.as_view(), name='hod-requests'),
    path('hod/timetable-overview/', hod_views.HODTimetableOverviewView.as_view(), name='hod-overview'),
    path('hod/students/', hod_views.HODStudentsView.as_view(), name='hod-students'),
    path('hod/lecturers/', hod_views.HODLecturersView.as_view(), name='hod-lecturers'),
    path('hod/units/', hod_views.HODUnitsView.as_view(), name='hod-units'),
    path('hod/grades/', hod_views.HODGradesView.as_view(), name='hod-grades'),
    path('hod/timetable/', hod_views.HODTimetableView.as_view(), name='hod-timetable'),

    # Lecturer endpoints
    path('lecturer/units/', lecturer_views.LecturerUnitsView.as_view(), name='lecturer-units'),
    path('lecturer/schedule/', lecturer_views.LecturerScheduleView.as_view(), name='lecturer-schedule'),
    path('lecturer/students/', lecturer_views.LecturerStudentsView.as_view(), name='lecturer-students'),
    path('lecturer/attendance/', lecturer_views.LecturerAttendanceView.as_view(), name='lecturer-attendance'),
    path('lecturer/materials/', lecturer_views.LecturerMaterialsView.as_view(), name='lecturer-materials'),
    path('lecturer/change-requests/', lecturer_views.LecturerChangeRequestsView.as_view(), name='lecturer-requests'),
    path('lecturer/availability/', lecturer_views.LecturerAvailabilityView.as_view(), name='lecturer-availability'),
    path('units/<int:pk>/students/', unit_views.UnitStudentsView.as_view(), name='unit-students'),

    # Dean endpoints
    path('dean/dashboard/', dean_views.DeanDashboardView.as_view(), name='dean-dashboard'),
    path('dean/school-overview/', dean_views.DeanSchoolOverviewView.as_view(), name='dean-school-overview'),
    path('dean/departments/', dean_views.DeanDepartmentsView.as_view(), name='dean-departments'),
    path('dean/timetables/', dean_views.DeanTimetablesView.as_view(), name='dean-timetables'),
    path('dean/reports/', dean_views.DeanReportsView.as_view(), name='dean-reports'),
    path('dean/students/', dean_views.DeanStudentsView.as_view(), name='dean-students'),
    path('dean/lecturers/', dean_views.DeanLecturersView.as_view(), name='dean-lecturers'),
    path('dean/units/', dean_views.DeanUnitsView.as_view(), name='dean-units'),
    path('dean/grades/', dean_views.DeanGradesView.as_view(), name='dean-grades'),
    path('dean/timetable-requests/', dean_views.DeanTimetableRequestsView.as_view(), name='dean-timetable-requests'),
    path('dean/timetable/', dean_views.DeanFullTimetableView.as_view(), name='dean-full-timetable'),
    path('dean/generate-exam/', dean_views.DeanGenerateExamTimetableView.as_view(), name='dean-generate-exam'),

    # Announcements & preferences
    path('announcements/', announcement.AnnouncementListCreateView.as_view(), name='announcements'),
    path('notification-preferences/', notification_preferences.NotificationPreferenceView.as_view(), name='notification-preferences'),

    # Student endpoints
    path('student/units/', student_views.StudentUnitsView.as_view(), name='student-units'),
    path('student/attendance/', student_views.StudentAttendanceView.as_view(), name='student-attendance'),
    path('student/grades/', student_views.StudentGradesView.as_view(), name='student-grades'),
    path('student/exams/', student_views.StudentExamsView.as_view(), name='student-exams'),
    path('materials/', student_views.StudentMaterialsView.as_view(), name='materials-list'),
    path('notices/', student_views.NoticesView.as_view(), name='notices-list'),

    # Timetable management (includes generation, slots, role‑specific timetables, etc.)
    path('timetables/', include('scheduler_app.urls.timetables')),

    # Additional modules
    path('auth/', include('scheduler_app.urls.auth')),
    path('users/', include('scheduler_app.urls.users')),
    path('notifications/', include('scheduler_app.urls.notifications')),
    path('reports/', include('scheduler_app.urls.reports')),
    path('schools/', include('scheduler_app.urls.schools')),
    path('venues/', include('scheduler_app.urls.venues')),
    path('departments/', include('scheduler_app.urls.departments')),
    path('courses/', include('scheduler_app.urls.courses')),

    # Events, System Logs, HOD Activities, Lecturers List, Students List
    path('events/', include('scheduler_app.urls.events')),
    path('system-logs/', include('scheduler_app.urls.system_logs')),
    path('hod/activities/', include('scheduler_app.urls.hod_activities')),
    path('lecturers/', include('scheduler_app.urls.lecturers')),
    path('students/', include('scheduler_app.urls.students')),

    # University timetabler endpoints
    path('university-timetabler/dashboard/', university_timetabler_views.UniversityTimetablerDashboardView.as_view(), name='university-dashboard'),
    path('university-timetabler/schools/', university_timetabler_views.UniversityTimetablerSchoolsView.as_view(), name='university-schools'),
    path('university-timetabler/departments/', university_timetabler_views.UniversityTimetablerDepartmentsView.as_view(), name='university-departments'),
    path('university-timetabler/timetables/', university_timetabler_views.UniversityTimetablerTimetablesView.as_view(), name='university-timetables'),
    path('university-timetabler/requests/', university_timetabler_views.UniversityTimetablerRequestsView.as_view(), name='university-requests'),
    path('university-timetabler/conflicts/', university_timetabler_views.UniversityTimetablerConflictsView.as_view(), name='university-conflicts'),
    path('university-timetabler/check-conflicts/', university_timetabler_views.UniversityTimetablerCheckVenueConflictsView.as_view(), name='university-check-conflicts'),
    path('university-timetabler/venues/', university_timetabler_views.UniversityTimetablerVenuesView.as_view(), name='university-venues'),
    path('university-timetabler/resolve-conflict/<int:conflict_id>/', university_timetabler_views.UniversityTimetablerResolveConflictView.as_view(), name='university-resolve-conflict'),
    path('university-timetabler/generate-exam/', university_timetabler_views.GenerateExamTimetableView.as_view(), name='university-generate-exam'),
]