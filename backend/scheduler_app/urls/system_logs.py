from django.urls import path
from scheduler_app.views.system_logs import SystemLogsListView

urlpatterns = [
    path('', SystemLogsListView.as_view(), name='system_logs_list'),
]