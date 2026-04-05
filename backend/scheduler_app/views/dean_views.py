from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, Q, Avg
from django.shortcuts import get_object_or_404

from ..models import (
    School, Department, Lecturer, Student, Timetable,
    TimetableSlot, Unit, Course, StudentUnit, Grade, CustomUser
)
from ..serializers import (
    SchoolSerializer,
    DepartmentSerializer,
    TimetableSerializer,
    StudentSerializer,
    LecturerSerializer,
    UnitSerializer,
    TimetableSlotSerializer,
)
from .permissions import IsDean

try:
    from ..tasks import generate_exam_timetable_task
except ImportError:
    generate_exam_timetable_task = None


def get_department_hod_name(department):
    """
    Helper to get the HOD name for a department.
    Priority:
      1. department.hod (CustomUser) – get_full_name()
      2. Primary lecturer from LecturerDepartment (is_primary=True)
      3. Any lecturer from LecturerDepartment
      4. Fallback to 'Not assigned'
    """
    if department.hod:
        return department.hod.get_full_name() or 'Not assigned'
    
    primary = department.lecturer_assignments.filter(is_primary=True).first()
    if primary and primary.lecturer and primary.lecturer.user:
        return primary.lecturer.user.get_full_name()
    
    any_assign = department.lecturer_assignments.first()
    if any_assign and any_assign.lecturer and any_assign.lecturer.user:
        return any_assign.lecturer.user.get_full_name()
    
    return 'Not assigned'


class DeanDashboardView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )

        departments = Department.objects.filter(school=school)
        departments_count = departments.count()
        lecturers_count = Lecturer.objects.filter(departments__school=school).distinct().count()
        students_count = Student.objects.filter(course__department__school=school).count()
        timetables_count = Timetable.objects.filter(school=school).count()
        published_timetables = Timetable.objects.filter(school=school, status='published').count()
        draft_timetables = Timetable.objects.filter(school=school, status='draft').count()
        units_count = Unit.objects.filter(course__department__school=school).count()
        courses_count = Course.objects.filter(department__school=school).count()

        data = {
            'school_name': school.name,
            'school_code': school.code,
            'departments': departments_count,
            'lecturers': lecturers_count,
            'students': students_count,
            'units': units_count,
            'courses': courses_count,
            'timetables': {
                'total': timetables_count,
                'published': published_timetables,
                'draft': draft_timetables,
            }
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanSchoolOverviewView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = SchoolSerializer(school)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanDepartmentsView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )

        departments = Department.objects.filter(school=school).select_related('hod').prefetch_related(
            'lecturer_assignments__lecturer__user'
        ).annotate(
            lecturer_count=Count('lecturer_assignments__lecturer', distinct=True),
            student_count=Count('courses__students', distinct=True)
        )

        data = []
        for dept in departments:
            hod_name = get_department_hod_name(dept)
            hod_email = None
            if dept.hod and dept.hod.email:
                hod_email = dept.hod.email
            else:
                primary = dept.lecturer_assignments.filter(is_primary=True).first()
                if primary and primary.lecturer and primary.lecturer.user and primary.lecturer.user.email:
                    hod_email = primary.lecturer.user.email
                elif any_assign := dept.lecturer_assignments.first():
                    if any_assign.lecturer and any_assign.lecturer.user and any_assign.lecturer.user.email:
                        hod_email = any_assign.lecturer.user.email

            data.append({
                'id': dept.id,
                'name': dept.name,
                'code': dept.code,
                'hod_name': hod_name,
                'hod_email': hod_email,
                'lecturer_count': dept.lecturer_count,
                'student_count': dept.student_count,
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanTimetablesView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        timetables = Timetable.objects.filter(school=school).select_related('school', 'generated_by')
        status_filter = request.query_params.get('status')
        if status_filter:
            timetables = timetables.filter(status=status_filter)
        serializer = TimetableSerializer(timetables, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanReportsView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        total_departments = Department.objects.filter(school=school).count()
        total_lecturers = Lecturer.objects.filter(departments__school=school).distinct().count()
        total_students = Student.objects.filter(course__department__school=school).count()
        total_units = Unit.objects.filter(course__department__school=school).count()
        total_courses = Course.objects.filter(department__school=school).count()
        timetables_count = Timetable.objects.filter(school=school).count()
        published_timetables = Timetable.objects.filter(school=school, status='published').count()
        conflicts = 0

        data = {
            'school': school.name,
            'total_departments': total_departments,
            'total_lecturers': total_lecturers,
            'total_students': total_students,
            'total_units': total_units,
            'total_courses': total_courses,
            'timetables': timetables_count,
            'published_timetables': published_timetables,
            'conflicts': conflicts,
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanStudentsView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        students = Student.objects.filter(
            course__department__school=school
        ).select_related('user', 'course')
        serializer = StudentSerializer(students, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanLecturersView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        lecturers = Lecturer.objects.filter(
            departments__school=school
        ).distinct().select_related('user')
        serializer = LecturerSerializer(lecturers, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanUnitsView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        units = Unit.objects.filter(
            course__department__school=school
        ).select_related('course')
        serializer = UnitSerializer(units, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanGradesView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        units = Unit.objects.filter(
            course__department__school=school
        ).annotate(
            avg_grade=Avg('enrolled_students__grades__total'),
            total_students=Count('enrolled_students', distinct=True),
            passed=Count('enrolled_students__grades', filter=Q(enrolled_students__grades__total__gte=40)),
            total_grades=Count('enrolled_students__grades')
        )
        grade_summary = []
        for unit in units:
            total_students = unit.total_students
            total_grades = unit.total_grades
            passed = unit.passed
            pass_rate = (passed / total_grades * 100) if total_grades else 0
            grade_summary.append({
                'unit_code': unit.code,
                'unit_name': unit.name,
                'average_score': round(unit.avg_grade, 1) if unit.avg_grade else None,
                'students_count': total_students,
                'pass_rate': round(pass_rate, 1),
            })
        response = Response(grade_summary)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanTimetableRequestsView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        return Response([])


class DeanFullTimetableView(APIView):
    """
    Returns all timetable slots for the dean's school.
    Uses the latest generated/published timetable for the school.
    """
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        latest_timetable = Timetable.objects.filter(
            school=school,
            status__in=['published', 'generated']
        ).order_by('-generated_at').first()

        if not latest_timetable:
            return Response([])

        slots = TimetableSlot.objects.filter(
            timetable=latest_timetable
        ).select_related('unit', 'lecturer', 'venue').order_by('week_number', 'day', 'time_slot')
        serializer = TimetableSlotSerializer(slots, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanHODsView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )
        departments = Department.objects.filter(school=school).select_related('hod')
        hod_list = []
        for dept in departments:
            if dept.hod:
                hod_list.append({
                    'id': dept.hod.id,
                    'name': dept.hod.get_full_name(),
                    'email': dept.hod.email,
                    'department': dept.name,
                    'department_id': dept.id,
                })
        response = Response(hod_list)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DeanGenerateExamTimetableView(APIView):
    permission_classes = [IsAuthenticated, IsDean]

    def post(self, request):
        school = request.user.dean_of.first()
        if not school:
            return Response(
                {"error": "You are not assigned as dean of any school."},
                status=status.HTTP_404_NOT_FOUND
            )

        semester = request.data.get('semester')
        academic_year = request.data.get('academic_year')
        start_date = request.data.get('start_date')
        end_date = request.data.get('end_date')
        exam_type = request.data.get('exam_type')
        algorithm = request.data.get('algorithm', 'genetic')
        consider_existing = request.data.get('consider_existing', False)

        if not all([semester, academic_year, start_date, end_date, exam_type]):
            return Response({'success': False, 'message': 'Missing required fields'}, status=400)

        if exam_type not in ['cat', 'exam']:
            return Response({'success': False, 'message': 'exam_type must be "cat" or "exam"'}, status=400)

        payload = {
            'scope_type': 'school',
            'school_id': school.school_id,
            'department_id': None,
            'semester': semester,
            'academic_year': academic_year,
            'start_date': start_date,
            'end_date': end_date,
            'exam_type': exam_type,
            'algorithm': algorithm,
            'consider_existing': consider_existing,
            'user_id': request.user.id,
        }

        if generate_exam_timetable_task:
            try:
                generate_exam_timetable_task.delay(payload)
                return Response({'success': True, 'message': 'Exam timetable generation started'}, status=202)
            except Exception as e:
                return Response({'success': False, 'message': f'Failed to start task: {str(e)}'}, status=500)
        else:
            return Response({'success': True, 'message': 'Exam generation request received (mock)'}, status=200)