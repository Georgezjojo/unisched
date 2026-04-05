from rest_framework import generics
from rest_framework.permissions import AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from ..models import Department
from ..serializers import DepartmentSerializer


class DepartmentListView(generics.ListAPIView):
    """
    List all departments, optionally filtered by school.
    Accessible without authentication (for registration page).
    """
    permission_classes = [AllowAny]
    serializer_class = DepartmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['school']

    def get_queryset(self):
        # Prefetch school and hod (the user object) to reduce database queries
        return Department.objects.all().select_related('school', 'hod')

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Cache for 60 seconds to reduce repeated requests on registration page
        response['Cache-Control'] = 'public, max-age=60'
        return response


class DepartmentDetailView(generics.RetrieveAPIView):
    """
    Retrieve a single department.
    Accessible without authentication (for public views).
    """
    permission_classes = [AllowAny]
    queryset = Department.objects.all().select_related('school', 'hod')
    serializer_class = DepartmentSerializer
    lookup_field = 'id'