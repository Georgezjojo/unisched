from rest_framework import generics, filters
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from ..models import TimetableConstraint
from ..serializers import TimetableConstraintSerializer
from .permissions import IsAdmin, IsUniversityTimetabler

class TimetableConstraintListView(generics.ListCreateAPIView):
    """
    List and create timetable constraints.
    Only admin and university timetabler can create.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = TimetableConstraintSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['constraint_type', 'is_active']
    search_fields = ['key', 'value']

    def get_queryset(self):
        # Everyone authenticated can view constraints
        return TimetableConstraint.objects.filter(is_active=True)

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAuthenticated(), IsAdmin() | IsUniversityTimetabler()]
        return super().get_permissions()


class TimetableConstraintDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a timetable constraint.
    Only admin and university timetabler can modify.
    """
    permission_classes = [IsAuthenticated]
    queryset = TimetableConstraint.objects.all()
    serializer_class = TimetableConstraintSerializer
    lookup_field = 'pk'

    def get_permissions(self):
        if self.request.method in ['PUT', 'PATCH', 'DELETE']:
            return [IsAuthenticated(), IsAdmin() | IsUniversityTimetabler()]
        return super().get_permissions()