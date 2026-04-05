from django.urls import path
from scheduler_app.views.student_views import NoticesView

urlpatterns = [
    path('', NoticesView.as_view(), name='notices-list'),
]