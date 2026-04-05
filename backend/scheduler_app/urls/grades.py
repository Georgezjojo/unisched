from django.urls import path
from scheduler_app.views import grades

urlpatterns = [
    path('', grades.student_grades, name='student-grades'),
]