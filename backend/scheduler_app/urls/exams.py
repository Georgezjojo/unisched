from django.urls import path
from scheduler_app.views import exams

urlpatterns = [
    path('', exams.student_exams, name='student-exams'),
]