from django.urls import path
from scheduler_app.views.timetables import (
    TimetableListView,
    TimetableCreateView,
    TimetableDetailView,
    TimetableUpdateView,
    TimetableDeleteView,
    TimetablePublishView,
    TimetableApproveView,
    TimetableSlotListView,
    TimetableSlotCreateView,
    TimetableSlotDetailView,
    TimetableSlotUpdateView,
    TimetableSlotDeleteView,
    StudentTimetableView,
    LecturerTimetableView,
    ExportTimetableAsPDFView,
    ExportTimetableAsExcelView,
    DownloadUniversityTimetableView,
    CheckConflictsView,
    ResolveConflictsView,
    DepartmentTimetableWeekView,
    DepartmentTimetableExportPDFView,   # <-- added
    DepartmentTimetableExportExcelView, # <-- added
    TimetableDayView,                   # <-- added
    TimetableWeekView,                  # <-- added
    TimetableMonthView,                 # <-- added
)
# Import generation views from the new file
from scheduler_app.views.timetable_generation_views import (
    GenerateTimetableView,
    GenerationStatusView,
    GenerateTimetablePreviewView,
)

urlpatterns = [
    # Timetable management
    path('', TimetableListView.as_view(), name='timetable_list'),
    path('create/', TimetableCreateView.as_view(), name='timetable_create'),
    path('<uuid:pk>/', TimetableDetailView.as_view(), name='timetable_detail'),
    path('<uuid:pk>/update/', TimetableUpdateView.as_view(), name='timetable_update'),
    path('<uuid:pk>/delete/', TimetableDeleteView.as_view(), name='timetable_delete'),
    path('<uuid:pk>/publish/', TimetablePublishView.as_view(), name='timetable_publish'),
    path('<uuid:pk>/approve/', TimetableApproveView.as_view(), name='timetable_approve'),

    # AI Generation
    path('generate/', GenerateTimetableView.as_view(), name='generate_timetable'),
    path('generate/status/<str:task_id>/', GenerationStatusView.as_view(), name='generation_status'),
    path('generate/preview/', GenerateTimetablePreviewView.as_view(), name='generate_preview'),

    # Timetable slots
    path('slots/', TimetableSlotListView.as_view(), name='timetable_slot_list'),
    path('slots/create/', TimetableSlotCreateView.as_view(), name='timetable_slot_create'),
    path('slots/<uuid:pk>/', TimetableSlotDetailView.as_view(), name='timetable_slot_detail'),
    path('slots/<uuid:pk>/update/', TimetableSlotUpdateView.as_view(), name='timetable_slot_update'),
    path('slots/<uuid:pk>/delete/', TimetableSlotDeleteView.as_view(), name='timetable_slot_delete'),

    # Department timetable views (for HOD/Dean)
    path('department/<int:department_id>/week/', DepartmentTimetableWeekView.as_view(), name='department_timetable_week'),
    path('department/<int:department_id>/export/pdf/', DepartmentTimetableExportPDFView.as_view(), name='department_timetable_pdf'),
    path('department/<int:department_id>/export/excel/', DepartmentTimetableExportExcelView.as_view(), name='department_timetable_excel'),

    # Student and lecturer timetables
    path('student/', StudentTimetableView.as_view(), name='student_timetable'),
    path('lecturer/', LecturerTimetableView.as_view(), name='lecturer_timetable'),

    # Download/Export
    path('<uuid:pk>/download/pdf/', ExportTimetableAsPDFView.as_view(), name='download_pdf'),
    path('<uuid:pk>/download/excel/', ExportTimetableAsExcelView.as_view(), name='download_excel'),
    path('download/university/<str:format>/', DownloadUniversityTimetableView.as_view(), name='download_university_timetable'),

    # Conflict checking
    path('check-conflicts/', CheckConflictsView.as_view(), name='check_conflicts'),
    path('resolve-conflicts/', ResolveConflictsView.as_view(), name='resolve_conflicts'),

    # Day / Week / Month views (for individual timetables)
    path('<uuid:pk>/day/', TimetableDayView.as_view(), name='timetable_day'),
    path('<uuid:pk>/week/', TimetableWeekView.as_view(), name='timetable_week'),
    path('<uuid:pk>/month/', TimetableMonthView.as_view(), name='timetable_month'),
]