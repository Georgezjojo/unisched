from rest_framework import generics
from rest_framework.permissions import AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from ..models import Course
from ..serializers import CourseSerializer


class CourseListView(generics.ListAPIView):
    """
    List all courses, optionally filtered by department.
    Accessible without authentication (for registration page).
    """
    permission_classes = [AllowAny]
    serializer_class = CourseSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['department', 'level']

    def get_queryset(self):
        # Use select_related to reduce database queries
        return Course.objects.all().select_related('department')

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        # Cache for 60 seconds to reduce repeated requests on registration page
        response['Cache-Control'] = 'public, max-age=60'
        return response


class CourseDetailView(generics.RetrieveAPIView):
    """
    Retrieve a single course.
    Accessible without authentication (for public views).
    """
    permission_classes = [AllowAny]
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    lookup_field = 'id'