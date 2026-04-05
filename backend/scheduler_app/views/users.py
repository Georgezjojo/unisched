# backend/scheduler_app/views/users.py
from rest_framework import generics, filters, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q
from ..models import CustomUser, Student, Lecturer, Department, LecturerDepartment
from ..serializers import (
    StudentSerializer,
    LecturerSerializer,
    CustomUserSerializer,
    DepartmentSerializer,
    UserUpdateSerializer,
)
from .permissions import (
    IsAdmin,
    IsAdminOrHOD,
    IsAdminOrHODOrSelf,
    IsHOD,
    IsDean,
)


# ==================== PROFILE VIEW (GET + PATCH) ====================
class UserProfileView(APIView):
    """
    Get or update the current user's profile.
    GET: returns user data
    PATCH: updates first_name, last_name, phone_number, profile_picture
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Return the current user's profile data."""
        user = request.user
        serializer = CustomUserSerializer(user)
        data = serializer.data

        # Add role-specific extra fields (admission number, course, etc.)
        if user.role == 'student':
            try:
                student = Student.objects.get(user=user)
                data['admission_number'] = student.registration_number
                data['year_of_study'] = student.year_of_study
                data['current_semester'] = student.current_semester
                data['course'] = {
                    'id': student.course.id,
                    'name': student.course.name,
                    'code': student.course.code,
                } if student.course else None
            except Student.DoesNotExist:
                pass
        elif user.role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=user)
                data['title'] = lecturer.title
                data['specialization'] = lecturer.specialization
                data['departments_detail'] = [
                    {'department_name': ld.department.name, 'is_primary': ld.is_primary}
                    for ld in lecturer.department_assignments.all()
                ]
                primary = lecturer.primary_department()
                if primary:
                    data['primary_department'] = primary.name
            except Lecturer.DoesNotExist:
                pass
        elif user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                data['department'] = {'id': department.id, 'name': department.name}
                data['department']['school'] = department.school.name if department.school else None
        elif user.role == 'dean':
            school = user.dean_of.first()
            if school:
                data['school'] = {'id': school.id, 'name': school.name, 'code': school.code}

        return Response(data)

    def patch(self, request):
        """Update the current user's profile (supports multipart/form-data for images)."""
        user = request.user
        serializer = UserUpdateSerializer(user, data=request.data, partial=True)

        if serializer.is_valid():
            serializer.save()
            # Return updated user data using the same structure as GET
            return self.get(request)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# ==================== STUDENT VIEWS ====================
class StudentListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    serializer_class = StudentSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['course', 'year_of_study', 'current_semester']
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'registration_number']
    ordering_fields = ['registration_number', 'year_of_study']

    def get_queryset(self):
        user = self.request.user
        if user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                return Student.objects.filter(course__department=department)
        return Student.objects.all()


class StudentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHODOrSelf]
    queryset = Student.objects.all()
    serializer_class = StudentSerializer
    lookup_field = 'pk'


class StudentRegisterView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]

    def post(self, request):
        data = request.data.copy()
        user_id = data.get('user_id')
        if not user_id:
            return Response({
                'success': False,
                'message': 'User ID is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = CustomUser.objects.get(pk=user_id)
            if Student.objects.filter(user=user).exists():
                return Response({
                    'success': False,
                    'message': 'Student profile already exists for this user'
                }, status=status.HTTP_400_BAD_REQUEST)

            serializer = StudentSerializer(data=data)
            if serializer.is_valid():
                serializer.save(user=user)
                if user.role != 'student':
                    user.role = 'student'
                    user.save()
                return Response({
                    'success': True,
                    'message': 'Student registered successfully',
                    'student': serializer.data
                }, status=status.HTTP_201_CREATED)

            return Response({
                'success': False,
                'message': 'Invalid data',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        except CustomUser.DoesNotExist:
            return Response({
                'success': False,
                'message': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)


# ==================== LECTURER VIEWS ====================
class LecturerListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    serializer_class = LecturerSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['title']
    search_fields = ['user__username', 'user__first_name', 'user__last_name', 'specialization']
    ordering_fields = ['user__last_name', 'user__first_name']

    def get_queryset(self):
        user = self.request.user
        queryset = Lecturer.objects.all()
        if user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                queryset = queryset.filter(department_assignments__department=department)
        return queryset.distinct()


class LecturerDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHODOrSelf]
    queryset = Lecturer.objects.all()
    serializer_class = LecturerSerializer
    lookup_field = 'pk'


class LecturerRegisterView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]

    def post(self, request):
        data = request.data.copy()
        user_id = data.get('user_id')
        if not user_id:
            return Response({
                'success': False,
                'message': 'User ID is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = CustomUser.objects.get(pk=user_id)
            if Lecturer.objects.filter(user=user).exists():
                return Response({
                    'success': False,
                    'message': 'Lecturer profile already exists for this user'
                }, status=status.HTTP_400_BAD_REQUEST)

            # Ensure at least one department is provided
            if not data.get('departments'):
                return Response({
                    'success': False,
                    'message': 'At least one department must be assigned to the lecturer'
                }, status=status.HTTP_400_BAD_REQUEST)

            serializer = LecturerSerializer(data=data)
            if serializer.is_valid():
                serializer.save(user=user)
                if user.role != 'lecturer':
                    user.role = 'lecturer'
                    user.save()
                return Response({
                    'success': True,
                    'message': 'Lecturer registered successfully',
                    'lecturer': serializer.data
                }, status=status.HTTP_201_CREATED)

            return Response({
                'success': False,
                'message': 'Invalid data',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)

        except CustomUser.DoesNotExist:
            return Response({
                'success': False,
                'message': 'User not found'
            }, status=status.HTTP_404_NOT_FOUND)


# ==================== DEPARTMENT HOD & LECTURERS ====================
class DepartmentHODView(APIView):
    permission_classes = [IsAuthenticated, IsHOD]

    def get(self, request):
        user = request.user
        department = Department.objects.filter(hod=user).first()
        if not department:
            return Response({
                'success': False,
                'message': 'You are not assigned as HOD of any department'
            }, status=status.HTTP_400_BAD_REQUEST)

        serializer = DepartmentSerializer(department)
        return Response({
            'success': True,
            'department': serializer.data
        })


class DepartmentLecturersView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsHOD]
    serializer_class = LecturerSerializer

    def get_queryset(self):
        user = self.request.user
        department = Department.objects.filter(hod=user).first()
        if department:
            return Lecturer.objects.filter(department_assignments__department=department).distinct()
        return Lecturer.objects.none()


# ==================== USER MANAGEMENT (ADMIN) ====================
class UserListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['role', 'is_verified', 'is_active']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering_fields = ['username', 'date_joined']


class UserCreateView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    serializer_class = CustomUserSerializer


class UserDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    lookup_field = 'pk'


class UserUpdateView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    lookup_field = 'pk'


class UserDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = CustomUser.objects.all()
    serializer_class = CustomUserSerializer
    lookup_field = 'pk'