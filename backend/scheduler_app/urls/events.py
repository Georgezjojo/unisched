from django.urls import path
from scheduler_app.views.events import EventsListView

urlpatterns = [
    path('', EventsListView.as_view(), name='events_list'),
]