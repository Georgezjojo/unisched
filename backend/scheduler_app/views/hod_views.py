# backend/scheduler_app/views/hod_views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db.models import Q, Count, Avg
from ..models import (
    Department, Lecturer, LecturerUnit, TimetableSlot, LecturerDepartment,
    Student, Course, Unit, StudentUnit, Grade, SystemLog
)
from ..serializers import (
    StudentSerializer, LecturerSerializer, UnitSerializer, GradeSerializer,
    TimetableSlotSerializer, SystemLogSerializer
)


class HODActivitiesView(APIView):
    """
    Return recent system activities for the HOD's department.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        user_ids = set()
        user_ids.add(request.user.id)

        lecturer_users = Lecturer.objects.filter(
            department_assignments__department=department
        ).values_list('user_id', flat=True)
        user_ids.update(lecturer_users)

        student_users = Student.objects.filter(
            course__department=department
        ).values_list('user_id', flat=True)
        user_ids.update(student_users)

        logs = SystemLog.objects.filter(
            user_id__in=user_ids
        ).select_related('user').order_by('-created_at')[:20]

        serializer = SystemLogSerializer(logs, many=True)
        return Response(serializer.data)


class HODWorkloadView(APIView):
    """
    Return lecturer workload for the HOD's department.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        lecturer_ids = LecturerDepartment.objects.filter(
            department=department
        ).values_list('lecturer_id', flat=True).distinct()
        lecturers = Lecturer.objects.filter(pk__in=lecturer_ids).select_related('user')

        lecturer_units = LecturerUnit.objects.filter(lecturer__in=lecturers).select_related('unit')
        lecturer_units_map = {}
        for lu in lecturer_units:
            lecturer_units_map.setdefault(lu.lecturer_id, []).append(lu)

        data = []
        for lec in lecturers:
            units = lecturer_units_map.get(lec.id, [])
            total_hours = sum(lu.unit.weekly_hours for lu in units)
            workload_percentage = (total_hours / lec.max_weekly_hours * 100) if lec.max_weekly_hours else 0
            if workload_percentage > 80:
                status = 'High'
            elif workload_percentage < 40:
                status = 'Light'
            else:
                status = 'Normal'
            data.append({
                'lecturer_name': lec.user.get_full_name(),
                'units': len(units),
                'weekly_hours': total_hours,
                'workload_percentage': round(workload_percentage, 1),
                'status': status,
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODTimetableRequestsView(APIView):
    """
    Return pending timetable change requests for the department.
    Placeholder – implement when request model exists.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        response = Response([])
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def post(self, request):
        return Response({'detail': 'Request submitted (mock)'}, status=201)


class HODTimetableOverviewView(APIView):
    """
    Return a mini timetable overview for the department.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        slots = TimetableSlot.objects.filter(
            unit__course__department=department
        ).select_related('unit', 'lecturer', 'lecturer__user', 'venue').order_by('week_number', 'day', 'id')[:10]

        upcoming = []
        for s in slots:
            upcoming.append({
                'week': s.week_number,
                'day': s.day.capitalize(),
                'time': s.time_slot,
                'unit_code': s.unit.code,
                'unit_name': s.unit.name,
                'lecturer': s.lecturer.user.get_full_name(),
                'venue': s.venue.name,
            })

        data = {
            'upcoming_classes': upcoming,
            'total_slots': TimetableSlot.objects.filter(unit__course__department=department).count(),
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODStudentsView(APIView):
    """
    List students in the department's courses.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        students = Student.objects.filter(
            course__department=department
        ).select_related('user', 'course').order_by('registration_number')

        serializer = StudentSerializer(students, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODLecturersView(APIView):
    """
    List lecturers assigned to the department.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        lecturer_ids = LecturerDepartment.objects.filter(
            department=department
        ).values_list('lecturer_id', flat=True).distinct()
        lecturers = Lecturer.objects.filter(pk__in=lecturer_ids).select_related('user').order_by('user__first_name', 'user__last_name')

        serializer = LecturerSerializer(lecturers, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODUnitsView(APIView):
    """
    List units (courses) in the department, with student counts.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        units = Unit.objects.filter(
            course__department=department
        ).select_related('course').order_by('code', 'id')

        unit_ids = [u.id for u in units]
        student_counts = StudentUnit.objects.filter(unit_id__in=unit_ids).values('unit_id').annotate(
            student_count=Count('student', distinct=True)
        )
        count_map = {item['unit_id']: item['student_count'] for item in student_counts}

        data = []
        for unit in units:
            data.append({
                'id': unit.id,
                'code': unit.code,
                'name': unit.name,
                'course': unit.course.code,
                'semester': unit.semester,
                'year_of_study': unit.year_of_study,
                'student_count': count_map.get(unit.id, 0),
                'weekly_hours': unit.weekly_hours,
                'credit_hours': unit.credit_hours,
                'unit_type': unit.unit_type,
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODGradesView(APIView):
    """
    Return grade summary for the department (e.g., average per unit).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        units = Unit.objects.filter(course__department=department).order_by('code', 'id')

        unit_ids = [u.id for u in units]
        grades = Grade.objects.filter(student_unit__unit_id__in=unit_ids).select_related('student_unit__student')
        grade_data = {}
        for g in grades:
            grade_data.setdefault(g.student_unit.unit_id, []).append(g)

        data = []
        for unit in units:
            unit_grades = grade_data.get(unit.id, [])
            if unit_grades:
                avg_score = sum(g.total or 0 for g in unit_grades) / len(unit_grades)
                student_count = len(set(g.student_unit.student_id for g in unit_grades))
                data.append({
                    'unit_code': unit.code,
                    'unit_name': unit.name,
                    'student_count': student_count,
                    'average_score': round(avg_score, 2),
                })
            else:
                data.append({
                    'unit_code': unit.code,
                    'unit_name': unit.name,
                    'student_count': 0,
                    'average_score': None,
                })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODTimetableView(APIView):
    """
    Return all timetable slots for the department.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        slots = TimetableSlot.objects.filter(
            unit__course__department=department
        ).select_related('unit', 'lecturer', 'lecturer__user', 'venue').order_by('week_number', 'day', 'time_slot', 'id')

        serializer = TimetableSlotSerializer(slots, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODReportsSummaryView(APIView):
    """
    Return report summary for the department.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        total_units = Unit.objects.filter(course__department=department).count()
        total_students = Student.objects.filter(course__department=department).count()
        total_lecturers = Lecturer.objects.filter(department_assignments__department=department).distinct().count()
        total_lectures = TimetableSlot.objects.filter(unit__course__department=department).count()
        conflicts = 0

        data = {
            'total_units': total_units,
            'total_students': total_students,
            'total_lecturers': total_lecturers,
            'total_lectures': total_lectures,
            'conflicts': conflicts,
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response