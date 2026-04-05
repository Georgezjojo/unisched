from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from django.db.models import Q
from ..models import SystemLog
from ..serializers import SystemLogSerializer
from ..views.permissions import IsAdmin, IsUniversityTimetabler

class SystemLogsListView(APIView):
    """
    List system logs. Only admin or university timetabler can access.
    Supports filtering by log_type, user, and date range.
    """
    permission_classes = [IsAuthenticated, IsAdmin | IsUniversityTimetabler]

    def get(self, request):
        # Base queryset
        logs = SystemLog.objects.select_related('user').order_by('-created_at')

        # Filter by log_type
        log_type = request.query_params.get('log_type')
        if log_type:
            logs = logs.filter(log_type=log_type)

        # Filter by user ID
        user_id = request.query_params.get('user')
        if user_id:
            logs = logs.filter(user_id=user_id)

        # Filter by date range (start_date, end_date)
        start_date = request.query_params.get('start_date')
        if start_date:
            logs = logs.filter(created_at__gte=start_date)
        end_date = request.query_params.get('end_date')
        if end_date:
            logs = logs.filter(created_at__lte=end_date)

        # Pagination (optional, simple limit)
        limit = int(request.query_params.get('limit', 50))
        logs = logs[:limit]

        serializer = SystemLogSerializer(logs, many=True)
        return Response(serializer.data)