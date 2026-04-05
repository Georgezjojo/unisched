from django.urls import path
from scheduler_app.views.venues import *

urlpatterns = [
    # Venues
    path('', VenueListView.as_view(), name='venue_list'),
    path('create/', VenueCreateView.as_view(), name='venue_create'),
    path('<uuid:pk>/', VenueDetailView.as_view(), name='venue_detail'),
    path('<uuid:pk>/update/', VenueUpdateView.as_view(), name='venue_update'),
    path('<uuid:pk>/delete/', VenueDeleteView.as_view(), name='venue_delete'),
    
    # Availability checking
    path('check-availability/', CheckAvailabilityView.as_view(), name='check_availability'),
    path('find-alternative/', FindAlternativeVenueView.as_view(), name='find_alternative_venue'),
    
    # School events
    path('events/', VenueEventsView.as_view(), name='venue_events'),
    path('events/create/', CreateVenueEventView.as_view(), name='create_venue_event'),
    
    # Reports
    path('utilization/', VenueUtilizationView.as_view(), name='venue_utilization'),
    path('capacity/', VenueCapacityView.as_view(), name='venue_capacity'),
]