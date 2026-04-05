from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django_filters.rest_framework import DjangoFilterBackend
import django_filters
from ..models import *
from ..serializers import *
from .permissions import *


class SchoolListView(generics.ListAPIView):
    permission_classes = [AllowAny]   # public for dropdowns
    queryset = School.objects.all().select_related('dean')
    serializer_class = SchoolSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['name']


class SchoolDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    queryset = School.objects.all().select_related('dean')
    serializer_class = SchoolSerializer
    lookup_field = 'pk'


class DepartmentFilter(django_filters.FilterSet):
    school = django_filters.NumberFilter(field_name='school_id')

    class Meta:
        model = Department
        fields = ['school', 'name']


class DepartmentListView(generics.ListAPIView):
    permission_classes = [AllowAny]   # public for dropdowns
    serializer_class = DepartmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = DepartmentFilter

    def get_queryset(self):
        user = self.request.user
        if user.is_anonymous:
            return Department.objects.all()
        if user.role == 'hod':
            return Department.objects.filter(hod=user)
        elif user.role == 'school_timetabler':
            department = Department.objects.filter(timetabler=user).first()
            if department:
                return Department.objects.filter(school=department.school)
        return Department.objects.all()


class DepartmentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    lookup_field = 'pk'


class DepartmentCoursesView(APIView):
    permission_classes = [AllowAny]   # public for dropdowns (used in registration)

    def get(self, request, pk):
        try:
            department = Department.objects.get(pk=pk)
            courses = Course.objects.filter(department=department)
            serializer = CourseSerializer(courses, many=True)
            return Response({
                'success': True,
                'department': department.name,
                'courses': serializer.data
            })
        except Department.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Department not found'
            }, status=404)


class CourseFilter(django_filters.FilterSet):
    department = django_filters.NumberFilter(field_name='department_id')
    level = django_filters.CharFilter()

    class Meta:
        model = Course
        fields = ['department', 'level', 'name']


class CourseListView(generics.ListAPIView):
    permission_classes = [AllowAny]   # public for dropdowns
    serializer_class = CourseSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = CourseFilter

    def get_queryset(self):
        user = self.request.user
        if user.is_anonymous:
            return Course.objects.all()
        if user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department:
                return Course.objects.filter(department=department)
        return Course.objects.all()


class CourseDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    lookup_field = 'pk'


class CourseUnitsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            course = Course.objects.get(pk=pk)
            semester = request.query_params.get('semester')
            units = Unit.objects.filter(course=course)
            if semester:
                units = units.filter(semester=semester)
            serializer = UnitSerializer(units, many=True)
            unit_stats = {
                'total_units': units.count(),
                'core_units': units.filter(unit_type='core').count(),
                'elective_units': units.filter(unit_type='elective').count(),
                'semester_1_units': units.filter(semester=1).count(),
                'semester_2_units': units.filter(semester=2).count()
            }
            return Response({
                'success': True,
                'course': course.name,
                'units': serializer.data,
                'stats': unit_stats
            })
        except Course.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Course not found'
            }, status=404)


class UnitFilter(django_filters.FilterSet):
    course = django_filters.NumberFilter(field_name='course_id')
    semester = django_filters.NumberFilter()
    unit_type = django_filters.CharFilter()
    year_of_study = django_filters.NumberFilter()

    class Meta:
        model = Unit
        fields = ['course', 'semester', 'unit_type', 'year_of_study']


class UnitListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UnitSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = UnitFilter

    def get_queryset(self):
        user = self.request.user
        if user.role == 'student':
            try:
                student = Student.objects.get(user=user)
                return Unit.objects.filter(
                    course=student.course,
                    semester=student.current_semester
                )
            except Student.DoesNotExist:
                return Unit.objects.none()
        return Unit.objects.all()


class UnitDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Unit.objects.all()
    serializer_class = UnitSerializer
    lookup_field = 'pk'


class UnitLecturersView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            unit = Unit.objects.get(pk=pk)
            lecturer_units = LecturerUnit.objects.filter(unit=unit).select_related('lecturer')
            lecturers_data = []
            for lu in lecturer_units:
                lecturer_data = LecturerSerializer(lu.lecturer).data
                lecturer_data['preference_score'] = lu.preference_score
                lecturer_data['is_primary'] = lu.is_primary
                lecturers_data.append(lecturer_data)
            return Response({
                'success': True,
                'unit': unit.name,
                'lecturers': lecturers_data
            })
        except Unit.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Unit not found'
            }, status=404)


class UnitStudentsView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]

    def get(self, request, pk):
        try:
            unit = Unit.objects.get(pk=pk)
            student_units = StudentUnit.objects.filter(unit=unit).select_related('student')
            students_data = []
            for su in student_units:
                student_data = StudentSerializer(su.student).data
                student_data['registration_date'] = su.registration_date
                student_data['status'] = su.status
                students_data.append(student_data)
            return Response({
                'success': True,
                'unit': unit.name,
                'total_students': len(students_data),
                'students': students_data
            })
        except Unit.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Unit not found'
            }, status=404)


class SchoolEventListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SchoolEventSerializer

    def get_queryset(self):
        user = self.request.user
        school = None
        department_id = self.request.query_params.get('department')
        upcoming = self.request.query_params.get('upcoming') == 'true'

        # Start with events, select related to avoid N+1
        queryset = SchoolEvent.objects.select_related('venue', 'school', 'department')

        # Filter by department if provided
        if department_id:
            queryset = queryset.filter(department_id=department_id)

        # Filter by user's school/role if department not specified
        elif not department_id:
            if user.role == 'student':
                try:
                    student = Student.objects.get(user=user)
                    school = student.course.department.school
                except Student.DoesNotExist:
                    pass
            elif user.role == 'lecturer':
                try:
                    lecturer = Lecturer.objects.get(user=user)
                    dept_assignment = lecturer.department_assignments.first()
                    if dept_assignment:
                        school = dept_assignment.department.school
                except Lecturer.DoesNotExist:
                    pass
            elif user.role == 'hod':
                department = Department.objects.filter(hod=user).first()
                school = department.school if department else None
            elif user.role == 'school_timetabler':
                department = Department.objects.filter(timetabler=user).first()
                school = department.school if department else None
            elif user.role == 'dean':
                school = user.dean_of.first()

            if school:
                queryset = queryset.filter(school=school)

        # Filter by upcoming if requested
        if upcoming:
            from django.utils import timezone
            queryset = queryset.filter(start_datetime__gte=timezone.now())

        # Order by start_datetime
        queryset = queryset.order_by('start_datetime')

        # Limit to a reasonable number
        return queryset[:50]   # avoid too many records


class SchoolEventCreateView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    serializer_class = SchoolEventSerializer

    def perform_create(self, serializer):
        user = self.request.user
        serializer.save(organizer=user)
        event = serializer.instance
        self.check_venue_conflicts(event)

    def check_venue_conflicts(self, event):
        from ..models import TimetableSlot, Notification
        # Convert start_datetime to week number and day name
        start_week = event.start_datetime.isocalendar()[1]
        end_week = event.end_datetime.isocalendar()[1]
        day_name = event.start_datetime.strftime('%A').lower()

        conflicting_slots = TimetableSlot.objects.filter(
            venue=event.venue,
            week_number__gte=start_week,
            week_number__lte=end_week,
            day=day_name
        )
        if conflicting_slots.exists():
            for slot in conflicting_slots:
                Notification.objects.create(
                    user=slot.lecturer.user,
                    notification_type='venue_change',
                    channel='all',
                    title='Venue Conflict Detected',
                    message=f'Venue {event.venue.name} has been booked for a school event during your class time. Please check for alternative arrangements.',
                    data={
                        'event_title': event.title,
                        'event_time': event.start_datetime,
                        'original_slot': str(slot.slot_id)
                    },
                    scheduled_for=event.start_datetime
                )


class SchoolEventDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    queryset = SchoolEvent.objects.all()
    serializer_class = SchoolEventSerializer
    lookup_field = 'pk'