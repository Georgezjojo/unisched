from django.urls import path
from scheduler_app.views.reports import (
    # Existing views
    DashboardStatsView,
    TimetableSummaryView,
    ConflictReportView as OriginalConflictReportView,
    UtilizationReportView,
    LecturerWorkloadReportView,
    StudentAttendanceReportView,
    NotificationLogsView,
    SystemLogsView,
    ExportPDFReportView,
    ExportExcelReportView,
    # New views for reports dashboard
    ScheduleConflictReportView,
    SummaryReportView,
    OccupancyReportView,
    WorkloadReportView,
    UnitTypeReportView,
    TopVenuesReportView,
)

urlpatterns = [
    # Dashboard statistics
    path('dashboard-stats/', DashboardStatsView.as_view(), name='dashboard_stats'),
    
    # Timetable reports
    path('timetable-summary/', TimetableSummaryView.as_view(), name='timetable_summary'),
    path('conflict-report/', OriginalConflictReportView.as_view(), name='conflict_report'),
    path('utilization-report/', UtilizationReportView.as_view(), name='utilization_report'),

    # New analytics endpoints (for the reports dashboard)
    path('conflicts/', ScheduleConflictReportView.as_view(), name='report_conflicts'),
    path('summary/', SummaryReportView.as_view(), name='report_summary'),
    path('occupancy/', OccupancyReportView.as_view(), name='report_occupancy'),
    path('workload/', WorkloadReportView.as_view(), name='report_workload'),
    path('unit-types/', UnitTypeReportView.as_view(), name='report_unit_types'),
    path('top-venues/', TopVenuesReportView.as_view(), name='report_top_venues'),
    
    # User reports
    path('lecturer-workload/', LecturerWorkloadReportView.as_view(), name='lecturer_workload'),
    path('student-attendance/', StudentAttendanceReportView.as_view(), name='student_attendance'),
    
    # System reports
    path('notification-logs/', NotificationLogsView.as_view(), name='notification_logs'),
    path('system-logs/', SystemLogsView.as_view(), name='system_logs'),
    
    # Export reports
    path('export/pdf/', ExportPDFReportView.as_view(), name='export_pdf_report'),
    path('export/excel/', ExportExcelReportView.as_view(), name='export_excel_report'),
]