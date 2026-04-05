from rest_framework import generics, filters
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from ..models import StudentGroup, Department, School
from ..serializers import StudentGroupSerializer
from .permissions import IsAdminOrHOD, IsUniversityTimetabler, IsDean

class StudentGroupListView(generics.ListCreateAPIView):
    """
    List and create student groups.
    """
    permission_classes = [IsAuthenticated, IsAdminOrHOD, IsUniversityTimetabler, IsDean]
    serializer_class = StudentGroupSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['course', 'year_of_study']
    search_fields = ['name']
    ordering_fields = ['name', 'year_of_study']

    def get_queryset(self):
        user = self.request.user

        if user.role == 'hod':
            # HOD sees groups in their department
            department = Department.objects.filter(hod=user).first()
            if department:
                return StudentGroup.objects.filter(course__department=department)
            return StudentGroup.objects.none()

        elif user.role == 'university_timetabler':
            # University timetabler sees all groups (or could be scoped to all schools)
            # Since university timetabler has global access, we return all groups
            return StudentGroup.objects.all()

        elif user.role == 'dean':
            # Dean sees groups in their school
            school = user.dean_of.first()
            if school:
                return StudentGroup.objects.filter(course__department__school=school)
            return StudentGroup.objects.none()

        # Admin and others see all
        return StudentGroup.objects.all()


class StudentGroupDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a student group.
    """
    permission_classes = [IsAuthenticated, IsAdminOrHOD, IsUniversityTimetabler, IsDean]
    queryset = StudentGroup.objects.all()
    serializer_class = StudentGroupSerializer
    lookup_field = 'pk'