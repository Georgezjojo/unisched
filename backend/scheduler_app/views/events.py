from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from django.utils import timezone
from django.db.models import Q
from ..models import SchoolEvent
from ..serializers import SchoolEventSerializer  # assuming it exists

class EventsListView(APIView):
    """
    List upcoming events. Supports filtering by department and upcoming flag.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Base queryset
        events = SchoolEvent.objects.select_related('venue', 'school', 'department')

        # Filter by department if provided
        department_id = request.query_params.get('department')
        if department_id:
            events = events.filter(department_id=department_id)

        # Filter by upcoming (start_datetime >= now)
        if request.query_params.get('upcoming') == 'true':
            events = events.filter(start_datetime__gte=timezone.now())

        # Order by start_datetime ascending
        events = events.order_by('start_datetime')

        # Limit to a reasonable number (e.g., 20)
        events = events[:20]

        serializer = SchoolEventSerializer(events, many=True)
        return Response(serializer.data)