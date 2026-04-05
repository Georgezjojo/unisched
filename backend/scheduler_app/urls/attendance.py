from django.urls import path
from scheduler_app.views import attendance

urlpatterns = [
    path('', attendance.student_attendance, name='student-attendance'),
]