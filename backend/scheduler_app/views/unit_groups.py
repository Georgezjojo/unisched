from rest_framework import generics, filters, permissions
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from ..models import UnitGroup, Department, School
from ..serializers import UnitGroupSerializer

class CanManageUnitGroups(permissions.BasePermission):
    """
    Permission to manage unit groups: only admin, HOD, dean, and university timetabler.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.user.role in ['admin', 'hod', 'dean', 'university_timetabler']


class UnitGroupListView(generics.ListCreateAPIView):
    """
    List and create unit-group assignments.
    """
    serializer_class = UnitGroupSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['unit', 'group']
    search_fields = ['unit__code', 'group__name']

    def get_queryset(self):
        user = self.request.user
        if user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                return UnitGroup.objects.filter(unit__course__department=department)
            return UnitGroup.objects.none()
        elif user.role == 'university_timetabler':
            # University timetabler sees all unit groups (global access)
            return UnitGroup.objects.all()
        elif user.role == 'dean':
            school = user.dean_of.first()
            if school:
                return UnitGroup.objects.filter(unit__course__department__school=school)
            return UnitGroup.objects.none()
        elif user.role == 'admin':
            return UnitGroup.objects.all()
        return UnitGroup.objects.none()

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        else:
            return [CanManageUnitGroups()]


class UnitGroupDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a unit-group assignment.
    """
    queryset = UnitGroup.objects.all()
    serializer_class = UnitGroupSerializer
    lookup_field = 'pk'

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        else:
            return [CanManageUnitGroups()]