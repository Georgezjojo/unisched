from rest_framework import generics, filters
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from ..models import (
    LecturerAvailability, VenueAvailability,
    Lecturer, Department, Venue
)
from ..serializers import LecturerAvailabilitySerializer, VenueAvailabilitySerializer
from .permissions import IsAdminOrHOD, IsUniversityTimetabler, IsLecturer

# ---------- Lecturer Availability ----------
class LecturerAvailabilityListView(generics.ListCreateAPIView):
    """
    List and create lecturer availability.
    """
    permission_classes = [IsAuthenticated, IsAdminOrHOD | IsLecturer]
    serializer_class = LecturerAvailabilitySerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['lecturer', 'day_of_week', 'is_preferred']
    ordering_fields = ['day_of_week', 'start_time']

    def get_queryset(self):
        user = self.request.user
        # Lecturers can only see/edit their own availability
        if user.role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=user)
                return LecturerAvailability.objects.filter(lecturer=lecturer)
            except Lecturer.DoesNotExist:
                return LecturerAvailability.objects.none()
        # HOD sees department
        elif user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                return LecturerAvailability.objects.filter(lecturer__department=department)
            return LecturerAvailability.objects.none()
        # University timetabler sees all (global access)
        elif user.role == 'university_timetabler':
            return LecturerAvailability.objects.all()
        # Admin sees all
        return LecturerAvailability.objects.all()


class LecturerAvailabilityDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a lecturer availability.
    """
    permission_classes = [IsAuthenticated, IsAdminOrHOD | IsLecturer]
    queryset = LecturerAvailability.objects.all()
    serializer_class = LecturerAvailabilitySerializer
    lookup_field = 'pk'


# ---------- Venue Availability ----------
class VenueAvailabilityListView(generics.ListCreateAPIView):
    """
    List and create venue availability.
    """
    permission_classes = [IsAuthenticated, IsAdminOrHOD | IsUniversityTimetabler]
    serializer_class = VenueAvailabilitySerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['venue', 'day_of_week', 'is_maintenance']
    ordering_fields = ['day_of_week', 'start_time']

    def get_queryset(self):
        user = self.request.user
        if user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                return VenueAvailability.objects.filter(venue__school=department.school)
            return VenueAvailability.objects.none()
        elif user.role == 'university_timetabler':
            # University timetabler sees all venue availability (global access)
            return VenueAvailability.objects.all()
        # Admin sees all
        return VenueAvailability.objects.all()


class VenueAvailabilityDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a venue availability.
    """
    permission_classes = [IsAuthenticated, IsAdminOrHOD | IsUniversityTimetabler]
    queryset = VenueAvailability.objects.all()
    serializer_class = VenueAvailabilitySerializer
    lookup_field = 'pk'