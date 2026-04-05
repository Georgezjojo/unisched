# backend/scheduler_app/views/timetable_generation_views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from celery import current_app
from celery.result import AsyncResult
from django.db.models import Q

from ..models import School, Department, Course, Unit, Lecturer, Venue, Timetable, LecturerUnit, StudentUnit
from ..serializers import TimetableGenerationSerializer
from .permissions import CanGenerateTimetable


class GenerateTimetableView(APIView):
    """
    Starts a Celery task to generate a timetable using the AI scheduler.
    Supports scopes: 'university', 'school', 'department', 'course'.
    """
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request):
        serializer = TimetableGenerationSerializer(data=request.data)

        if serializer.is_valid():
            validated = serializer.validated_data
            user = request.user

            # Determine scope type and ID
            scope_type = validated.get('scope_type')  # 'university', 'school', 'department', 'course'
            scope_id = validated.get('scope_id')
            school = None

            if scope_type == 'university':
                # University-wide generation: no specific school
                if not (user.role == 'admin' or user.role == 'university_timetabler'):
                    return Response({
                        'success': False,
                        'message': 'Only admin or university timetabler can generate university-wide timetables.'
                    }, status=403)
                scope_id = None
                school = None

            elif scope_type == 'school':
                try:
                    school = School.objects.get(id=scope_id)
                except School.DoesNotExist:
                    return Response({'success': False, 'message': 'School not found'}, status=404)

            elif scope_type == 'department':
                try:
                    department = Department.objects.get(id=scope_id)
                    school = department.school
                except Department.DoesNotExist:
                    return Response({'success': False, 'message': 'Department not found'}, status=404)

            elif scope_type == 'course':
                try:
                    course = Course.objects.get(id=scope_id)
                    school = course.department.school
                except Course.DoesNotExist:
                    return Response({'success': False, 'message': 'Course not found'}, status=404)

            else:
                return Response({
                    'success': False,
                    'message': 'Invalid scope_type. Must be university, school, department, or course.'
                }, status=400)

            # Role-based validation for scopes other than university
            if scope_type != 'university':
                if user.role == 'admin':
                    pass  # admin can generate for any scope
                elif user.role == 'university_timetabler':
                    pass  # can generate for any scope
                elif user.role == 'dean':
                    if not user.dean_of.filter(id=school.id).exists():
                        return Response({'success': False, 'message': 'You are not the dean of this school.'}, status=403)
                elif user.role == 'hod':
                    if scope_type == 'department':
                        if department.hod != user:
                            return Response({'success': False, 'message': 'You are not the HOD of this department.'}, status=403)
                    elif scope_type == 'course':
                        if course.department.hod != user:
                            return Response({'success': False, 'message': 'You are not the HOD of this course\'s department.'}, status=403)
                    elif scope_type == 'school':
                        hod_dept = Department.objects.filter(hod=user, school=school).first()
                        if not hod_dept:
                            return Response({'success': False, 'message': 'You are not the HOD of any department in this school.'}, status=403)
                    else:
                        return Response({'success': False, 'message': 'Invalid scope for HOD generation.'}, status=403)
                else:
                    return Response({'success': False, 'message': 'You do not have permission to generate timetables.'}, status=403)

            semester = validated['semester']
            academic_year = validated['academic_year']
            academic_year_str = f"{academic_year}/{academic_year+1}"

            # Only check for existing timetables when generating university-wide.
            # For single scopes, we allow regeneration (no check).
            if scope_type == 'university':
                # Check if any school already has a timetable for this semester/year
                existing = Timetable.objects.filter(
                    semester=semester,
                    academic_year=academic_year_str
                ).exists()
                if existing:
                    return Response({
                        'success': False,
                        'message': 'At least one school already has a timetable for this semester and academic year. '
                                   'Please delete existing timetables first or generate per school.'
                    }, status=400)

            # Prepare task arguments
            task_args = {
                'scope_type': scope_type,
                'scope_id': scope_id,          # None for university
                'school_id': school.id if school else None,
                'semester': semester,
                'academic_year': academic_year_str,
                'user_id': user.id,
                'validated_data': validated
            }

            # Send task to Celery
            task = current_app.send_task(
                'scheduler_app.tasks.generate_timetable_task',
                args=[task_args]
            )

            return Response({
                'success': True,
                'message': 'Timetable generation started',
                'task_id': task.id
            })

        return Response({
            'success': False,
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=400)


class GenerationStatusView(APIView):
    """
    Poll the status of a Celery task that generates a timetable.
    """
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def get(self, request, task_id):
        task = AsyncResult(task_id, app=current_app)

        if task.state == 'PENDING':
            response = {
                'state': task.state,
                'status': 'Pending...'
            }
        elif task.state != 'FAILURE':
            info = task.info
            if isinstance(info, dict):
                response = {
                    'state': task.state,
                    'status': info.get('status', ''),
                    'progress': info.get('progress', 0),
                    'result': info
                }
            else:
                response = {
                    'state': task.state,
                    'status': str(info) if info else 'Error',
                    'error': True
                }
        else:
            response = {
                'state': task.state,
                'status': str(task.info) if task.info else 'Failed'
            }

        return Response(response)


class GenerateTimetablePreviewView(APIView):
    """
    Returns a preview of the data that will be used for timetable generation.
    """
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request):
        serializer = TimetableGenerationSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=400)

        validated = serializer.validated_data
        user = request.user

        # Determine scope type and ID
        scope_type = validated.get('scope_type')
        scope_id = validated.get('scope_id')
        school = None

        if scope_type == 'university':
            if not (user.role == 'admin' or user.role == 'university_timetabler'):
                return Response({
                    'success': False,
                    'message': 'Only admin or university timetabler can preview university-wide timetables.'
                }, status=403)
            # For university, we'll aggregate data across all schools
            schools = School.objects.all()
            total_units = 0
            total_lecturers = 0
            total_venues = 0
            units_without_lecturer = 0
            units_sample = []
            lecturers_sample = []

            for school in schools:
                departments = Department.objects.filter(school=school)
                courses = Course.objects.filter(department__in=departments)
                units = Unit.objects.filter(
                    course__in=courses,
                    semester=validated['semester']
                )
                total_units += units.count()

                # Count units without lecturers
                units_without = units.filter(~Q(qualified_lecturers__isnull=False)).count()
                units_without_lecturer += units_without

                # Sample a few units
                for u in units[:5]:
                    units_sample.append({
                        'code': u.code,
                        'name': u.name,
                        'has_lecturer': u.qualified_lecturers.exists()
                    })

                # Lecturers
                lecturers = Lecturer.objects.filter(
                    department_assignments__department__in=departments
                ).distinct()
                total_lecturers += lecturers.count()
                for l in lecturers[:5]:
                    lecturers_sample.append({
                        'name': f"{l.user.first_name} {l.user.last_name}".strip() or l.user.email,
                        'teachable_units': l.teachable_units.count()
                    })

                # Venues
                venues = Venue.objects.filter(Q(school=school) | Q(is_shared=True), is_active=True)
                total_venues += venues.count()

            return Response({
                'success': True,
                'scope_type': scope_type,
                'total_units': total_units,
                'total_lecturers': total_lecturers,
                'total_venues': total_venues,
                'units_without_lecturer': units_without_lecturer,
                'sample_units': units_sample,
                'sample_lecturers': lecturers_sample,
                'message': f'Preview for university-wide generation. {total_units} units, {total_lecturers} lecturers, {total_venues} venues.'
            })

        elif scope_type == 'school':
            try:
                school = School.objects.get(id=scope_id)
            except School.DoesNotExist:
                return Response({'success': False, 'message': 'School not found'}, status=404)

            departments = Department.objects.filter(school=school)
            courses = Course.objects.filter(department__in=departments)
            units = Unit.objects.filter(
                course__in=courses,
                semester=validated['semester']
            )
            total_units = units.count()
            units_without_lecturer = units.filter(~Q(qualified_lecturers__isnull=False)).count()

            lecturers = Lecturer.objects.filter(
                department_assignments__department__in=departments
            ).distinct()
            total_lecturers = lecturers.count()

            venues = Venue.objects.filter(Q(school=school) | Q(is_shared=True), is_active=True)
            total_venues = venues.count()

            # Sample data
            units_sample = []
            for u in units[:5]:
                units_sample.append({
                    'code': u.code,
                    'name': u.name,
                    'has_lecturer': u.qualified_lecturers.exists()
                })

            lecturers_sample = []
            for l in lecturers[:5]:
                lecturers_sample.append({
                    'name': f"{l.user.first_name} {l.user.last_name}".strip() or l.user.email,
                    'teachable_units': l.teachable_units.count()
                })

            return Response({
                'success': True,
                'scope_type': scope_type,
                'school_name': school.name,
                'total_units': total_units,
                'total_lecturers': total_lecturers,
                'total_venues': total_venues,
                'units_without_lecturer': units_without_lecturer,
                'sample_units': units_sample,
                'sample_lecturers': lecturers_sample,
                'message': f'Preview for {school.name}. {total_units} units, {total_lecturers} lecturers, {total_venues} venues.'
            })

        elif scope_type == 'department':
            try:
                department = Department.objects.get(id=scope_id)
                school = department.school
            except Department.DoesNotExist:
                return Response({'success': False, 'message': 'Department not found'}, status=404)

            # Units in this department's courses
            units = Unit.objects.filter(
                course__department=department,
                semester=validated['semester']
            )
            total_units = units.count()
            units_without_lecturer = units.filter(~Q(qualified_lecturers__isnull=False)).count()

            lecturers = Lecturer.objects.filter(
                department_assignments__department=department
            ).distinct()
            total_lecturers = lecturers.count()

            venues = Venue.objects.filter(Q(school=school) | Q(is_shared=True), is_active=True)
            total_venues = venues.count()

            # Sample data
            units_sample = []
            for u in units[:5]:
                units_sample.append({
                    'code': u.code,
                    'name': u.name,
                    'has_lecturer': u.qualified_lecturers.exists()
                })

            lecturers_sample = []
            for l in lecturers[:5]:
                lecturers_sample.append({
                    'name': f"{l.user.first_name} {l.user.last_name}".strip() or l.user.email,
                    'teachable_units': l.teachable_units.count()
                })

            return Response({
                'success': True,
                'scope_type': scope_type,
                'department_name': department.name,
                'school_name': school.name,
                'total_units': total_units,
                'total_lecturers': total_lecturers,
                'total_venues': total_venues,
                'units_without_lecturer': units_without_lecturer,
                'sample_units': units_sample,
                'sample_lecturers': lecturers_sample,
                'message': f'Preview for {department.name}. {total_units} units, {total_lecturers} lecturers, {total_venues} venues.'
            })

        elif scope_type == 'course':
            try:
                course = Course.objects.get(id=scope_id)
                school = course.department.school
            except Course.DoesNotExist:
                return Response({'success': False, 'message': 'Course not found'}, status=404)

            units = Unit.objects.filter(course=course, semester=validated['semester'])
            total_units = units.count()
            units_without_lecturer = units.filter(~Q(qualified_lecturers__isnull=False)).count()

            lecturers = Lecturer.objects.filter(
                teachable_units__unit__in=units
            ).distinct()
            total_lecturers = lecturers.count()

            venues = Venue.objects.filter(Q(school=school) | Q(is_shared=True), is_active=True)
            total_venues = venues.count()

            # Sample data
            units_sample = []
            for u in units[:5]:
                units_sample.append({
                    'code': u.code,
                    'name': u.name,
                    'has_lecturer': u.qualified_lecturers.exists()
                })

            lecturers_sample = []
            for l in lecturers[:5]:
                lecturers_sample.append({
                    'name': f"{l.user.first_name} {l.user.last_name}".strip() or l.user.email,
                    'teachable_units': l.teachable_units.count()
                })

            return Response({
                'success': True,
                'scope_type': scope_type,
                'course_name': course.name,
                'school_name': school.name,
                'total_units': total_units,
                'total_lecturers': total_lecturers,
                'total_venues': total_venues,
                'units_without_lecturer': units_without_lecturer,
                'sample_units': units_sample,
                'sample_lecturers': lecturers_sample,
                'message': f'Preview for {course.name}. {total_units} units, {total_lecturers} lecturers, {total_venues} venues.'
            })

        else:
            return Response({'success': False, 'message': 'Invalid scope_type'}, status=400)