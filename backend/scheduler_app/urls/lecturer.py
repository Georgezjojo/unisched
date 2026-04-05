from django.urls import path
from scheduler_app.views.lecturer_views import (
    LecturerUnitsView,
    LecturerScheduleView,
    LecturerStudentsView,
    LecturerAttendanceView,
    LecturerMaterialsView,
    LecturerChangeRequestsView,
    LecturerAvailabilityView,
    LecturersListView,   # new import
)

urlpatterns = [
    # Root list of lecturers
    path('', LecturersListView.as_view(), name='lecturers_list'),

    # Lecturer-specific endpoints (for authenticated lecturer)
    path('units/', LecturerUnitsView.as_view(), name='lecturer_units'),
    path('schedule/', LecturerScheduleView.as_view(), name='lecturer_schedule'),
    path('students/', LecturerStudentsView.as_view(), name='lecturer_students'),
    path('attendance/', LecturerAttendanceView.as_view(), name='lecturer_attendance'),
    path('materials/', LecturerMaterialsView.as_view(), name='lecturer_materials'),
    path('change-requests/', LecturerChangeRequestsView.as_view(), name='lecturer_requests'),
    path('availability/', LecturerAvailabilityView.as_view(), name='lecturer_availability'),
]