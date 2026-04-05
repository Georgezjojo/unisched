from django.urls import path
from scheduler_app.views.student_views import StudentsListView

urlpatterns = [
    path('', StudentsListView.as_view(), name='students_list'),
]