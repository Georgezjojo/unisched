from django.urls import path
from scheduler_app.views.lecturer_views import LecturersListView

urlpatterns = [
    path('', LecturersListView.as_view(), name='lecturers_list'),
]