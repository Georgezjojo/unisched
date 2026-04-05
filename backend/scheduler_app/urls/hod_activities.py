from django.urls import path
from scheduler_app.views.hod_activities import HODActivitiesView

urlpatterns = [
    path('', HODActivitiesView.as_view(), name='hod_activities'),
]