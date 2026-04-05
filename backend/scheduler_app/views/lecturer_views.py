from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from django.db.models import Count, Q, Case, When, IntegerField, Sum
from django.db.models import Prefetch
from ..models import (
    Lecturer, LecturerUnit, TimetableSlot, StudentUnit, Attendance,
    Material, LecturerAvailability, Unit
)
from ..serializers import (
    LecturerSerializer, TimetableSlotSerializer, MaterialSerializer,
    AttendanceSerializer, LecturerAvailabilitySerializer
)


def get_current_lecturer(user):
    """
    Helper to retrieve the Lecturer profile for the authenticated user.
    Returns None if not found.
    """
    try:
        return user.lecturer_profile  # related_name='lecturer_profile'
    except (AttributeError, Lecturer.DoesNotExist):
        return None


# ==================== NEW: Lecturers List ====================
class LecturersListView(APIView):
    """
    Return a list of all lecturers (optionally filtered by department).
    Uses pagination to return a structured response with count.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Optional filter by department ID
        department_id = request.query_params.get('department')
        queryset = Lecturer.objects.select_related('user').prefetch_related(
            'department_assignments__department'
        )
        if department_id:
            queryset = queryset.filter(department_assignments__department_id=department_id)
        queryset = queryset.distinct().order_by('user__first_name')

        # Paginate
        paginator = PageNumberPagination()
        paginator.page_size = request.query_params.get('page_size', 20)
        page = paginator.paginate_queryset(queryset, request, view=self)

        serializer = LecturerSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


# ==================== Existing Views ====================
class LecturerUnitsView(APIView):
    """
    Return the units taught by the current lecturer, with student counts.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        # Get all units taught by this lecturer
        lecturer_units = LecturerUnit.objects.filter(lecturer=lecturer).select_related('unit')
        unit_ids = [lu.unit.id for lu in lecturer_units]

        # Prefetch student counts in one query
        student_counts = StudentUnit.objects.filter(unit_id__in=unit_ids).values('unit_id').annotate(
            student_count=Count('student', distinct=True)
        )
        count_map = {item['unit_id']: item['student_count'] for item in student_counts}

        data = []
        for lu in lecturer_units:
            unit = lu.unit
            data.append({
                'id': unit.id,
                'code': unit.code,
                'name': unit.name,
                'students_count': count_map.get(unit.id, 0),
                'schedule_summary': None,
                'venue': None,
                'weekly_hours': unit.weekly_hours,
                'credit_hours': unit.credit_hours,
                'unit_type': unit.unit_type,
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class LecturerScheduleView(APIView):
    """
    Return the lecturer's schedule (timetable slots) for the current week.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        week = request.query_params.get('week')
        if week:
            try:
                week = int(week)
            except ValueError:
                week = None
        slots = TimetableSlot.objects.filter(lecturer=lecturer).select_related('unit', 'venue')
        if week:
            slots = slots.filter(week_number=week)
        slots = slots.order_by('week_number', 'day', 'time_slot')

        serializer = TimetableSlotSerializer(slots, many=True)
        data = {'slots': serializer.data}

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class LecturerStudentsView(APIView):
    """
    Return a list of students enrolled in the lecturer's units.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        units = LecturerUnit.objects.filter(lecturer=lecturer).values_list('unit_id', flat=True)
        student_units = StudentUnit.objects.filter(unit_id__in=units).select_related(
            'student', 'student__user', 'student__course'
        ).distinct()

        students_map = {}
        for su in student_units:
            student = su.student
            if student.id not in students_map:
                students_map[student.id] = {
                    'id': student.id,
                    'name': student.user.get_full_name(),
                    'reg_no': student.registration_number,
                    'course': student.course.code,
                    'units': []
                }
            students_map[student.id]['units'].append(su.unit.code)

        data = list(students_map.values())
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class LecturerAttendanceView(APIView):
    """
    Return attendance records for units taught by the lecturer.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        units = LecturerUnit.objects.filter(lecturer=lecturer).values_list('unit_id', flat=True)
        # Use annotation to get present/total counts per unit per date
        attendances = Attendance.objects.filter(
            student_unit__unit_id__in=units
        ).select_related('student_unit__unit')

        aggregated = attendances.values('student_unit__unit__code', 'date').annotate(
            present=Count(Case(When(status='present', then=1), output_field=IntegerField())),
            total=Count('id')
        ).order_by('date', 'student_unit__unit__code')

        data = []
        for agg in aggregated:
            data.append({
                'date': agg['date'].isoformat(),
                'unit_code': agg['student_unit__unit__code'],
                'present': agg['present'],
                'total': agg['total'],
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class LecturerMaterialsView(APIView):
    """
    Return teaching materials uploaded by the lecturer.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        materials = Material.objects.filter(lecturer=lecturer).select_related('unit', 'lecturer__user')
        serializer = MaterialSerializer(materials, many=True)
        data = serializer.data

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class LecturerChangeRequestsView(APIView):
    """
    Return change requests made by the lecturer.
    (Placeholder – real data would come from a ChangeRequest model.)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = []
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def post(self, request):
        return Response({'detail': 'Request submitted (mock)'}, status=201)


class LecturerAvailabilityView(APIView):
    """
    Return or update the lecturer's availability.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        availabilities = LecturerAvailability.objects.filter(lecturer=lecturer).order_by('day_of_week', 'start_time')
        serializer = LecturerAvailabilitySerializer(availabilities, many=True)

        grouped = {}
        for item in serializer.data:
            day = item['day_of_week']
            if day not in grouped:
                grouped[day] = []
            grouped[day].append(f"{item['start_time']}-{item['end_time']}")
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
        for day in days:
            if day not in grouped:
                grouped[day] = []
        data = {'weekly': grouped}

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def post(self, request):
        lecturer = get_current_lecturer(request.user)
        if not lecturer:
            return Response({"error": "Lecturer profile not found"}, status=404)

        weekly = request.data.get('weekly', {})
        LecturerAvailability.objects.filter(lecturer=lecturer).delete()
        for day, slots in weekly.items():
            for slot in slots:
                try:
                    start_time, end_time = slot.split('-')
                except ValueError:
                    continue
                LecturerAvailability.objects.create(
                    lecturer=lecturer,
                    day_of_week=day,
                    start_time=start_time,
                    end_time=end_time,
                    is_preferred=True
                )
        return Response({'detail': 'Availability updated successfully'}, status=200)