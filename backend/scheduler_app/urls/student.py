from django.urls import path
from scheduler_app.views.student_views import (
    StudentUnitsView,
    StudentAttendanceView,
    StudentGradesView,
    StudentExamsView,
    StudentMaterialsView,
    NoticesView,
    StudentsListView,
)

urlpatterns = [
    # Students list (root of /api/students/)
    path('', StudentsListView.as_view(), name='students_list'),

    # Student-specific endpoints (under /api/student/)
    path('units/', StudentUnitsView.as_view(), name='student_units'),
    path('attendance/', StudentAttendanceView.as_view(), name='student_attendance'),
    path('grades/', StudentGradesView.as_view(), name='student_grades'),
    path('exams/', StudentExamsView.as_view(), name='student_exams'),
    path('materials/', StudentMaterialsView.as_view(), name='student_materials'),
    path('notices/', NoticesView.as_view(), name='student_notices'),
]