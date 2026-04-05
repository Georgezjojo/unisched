from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db.models import Q, Count, Case, When, IntegerField, Value
from ..models import (
    Student, StudentUnit, Unit, Notice, Attendance, Grade, Exam, Material, TimetableSlot
)


class StudentsListView(APIView):
    """
    Return a list of all students (optionally filtered by department, course, etc.).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from ..models import Student
        queryset = Student.objects.select_related('user', 'course', 'course__department')
        # Optional filters
        department_id = request.query_params.get('department')
        if department_id:
            queryset = queryset.filter(course__department_id=department_id)
        course_id = request.query_params.get('course')
        if course_id:
            queryset = queryset.filter(course_id=course_id)
        # Simple pagination via query params
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        total = queryset.count()
        students = queryset.order_by('user__first_name')[start:end]
        data = []
        for s in students:
            data.append({
                'id': s.id,
                'student_id': str(s.student_id),
                'name': s.user.get_full_name(),
                'registration_number': s.registration_number,
                'email': s.user.email,
                'course': s.course.name,
                'course_code': s.course.code,
                'department': s.course.department.name,
                'year_of_study': s.year_of_study,
                'current_semester': s.current_semester,
            })
        return Response({
            'count': total,
            'next': None,
            'previous': None,
            'results': data,
        })


class StudentUnitsView(APIView):
    """
    Return the units the currently authenticated student is enrolled in,
    including actual schedule, venue, and attendance percentage.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(user=request.user)
        except Student.DoesNotExist:
            return Response({"error": "User is not a student"}, status=403)

        student_units = StudentUnit.objects.filter(
            student=student, status='registered'
        ).select_related('unit')

        # Prefetch qualified lecturers for all units
        unit_ids = [su.unit.id for su in student_units]
        units_with_lecturers = Unit.objects.filter(id__in=unit_ids).prefetch_related('qualified_lecturers__lecturer__user')

        # Build a map of unit_id -> lecturer_name (primary first, else first)
        lecturer_map = {}
        for unit in units_with_lecturers:
            primary = unit.qualified_lecturers.filter(is_primary=True).first()
            if primary:
                lecturer_map[unit.id] = primary.lecturer.user.get_full_name()
            else:
                first = unit.qualified_lecturers.first()
                lecturer_map[unit.id] = first.lecturer.user.get_full_name() if first else "TBA"

        # Compute attendance percentages using annotations
        attendance_data = {}
        attendance_qs = Attendance.objects.filter(
            student_unit__in=student_units
        ).values('student_unit_id').annotate(
            present=Count(Case(When(status='present', then=1), output_field=IntegerField())),
            total=Count('id')
        )
        for att in attendance_qs:
            attendance_data[att['student_unit_id']] = {
                'present': att['present'],
                'total': att['total'],
                'percentage': round((att['present'] / att['total']) * 100) if att['total'] else 0
            }

        units = []
        for su in student_units:
            unit = su.unit
            lecturer_name = lecturer_map.get(unit.id, "TBA")
            # Find a timetable slot for this unit
            slot = TimetableSlot.objects.filter(
                unit=unit,
                timetable__semester=student.current_semester,
                timetable__status='published'
            ).select_related('venue').first()
            schedule = f"{slot.day.capitalize()} {slot.time_slot}" if slot else "TBA"
            venue = slot.venue.name if slot and slot.venue else "TBA"
            att_info = attendance_data.get(su.id, {'present': 0, 'total': 0, 'percentage': 0})
            attendance_percentage = att_info['percentage']

            units.append({
                'id': unit.id,
                'unit_id': str(unit.unit_id),
                'code': unit.code,
                'name': unit.name,
                'lecturer': lecturer_name,
                'schedule': schedule,
                'venue': venue,
                'attendance_percentage': attendance_percentage
            })

        response = Response(units)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class StudentAttendanceView(APIView):
    """
    Return attendance records for the currently authenticated student.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(user=request.user)
        except Student.DoesNotExist:
            return Response({"error": "User is not a student"}, status=403)

        student_units = StudentUnit.objects.filter(student=student, status='registered')
        attendance_records = Attendance.objects.filter(
            student_unit__in=student_units
        ).select_related('student_unit__unit').order_by('-date')

        data = []
        for att in attendance_records:
            data.append({
                'unit_code': att.student_unit.unit.code,
                'unit_name': att.student_unit.unit.name,
                'date': att.date.isoformat(),
                'status': att.status,
                'remark': att.remark or "",
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class StudentGradesView(APIView):
    """
    Return grade records for the currently authenticated student.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(user=request.user)
        except Student.DoesNotExist:
            return Response({"error": "User is not a student"}, status=403)

        student_units = StudentUnit.objects.filter(student=student, status='registered')
        grades = Grade.objects.filter(
            student_unit__in=student_units
        ).select_related('student_unit__unit').order_by('student_unit__unit__code')

        data = []
        for g in grades:
            data.append({
                'unit_code': g.student_unit.unit.code,
                'unit_name': g.student_unit.unit.name,
                'cat1': float(g.cat1) if g.cat1 else None,
                'cat2': float(g.cat2) if g.cat2 else None,
                'exam': float(g.exam) if g.exam else None,
                'total': float(g.total) if g.total else None,
                'grade': g.grade,
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class StudentExamsView(APIView):
    """
    Return exam schedule for the currently authenticated student.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(user=request.user)
        except Student.DoesNotExist:
            return Response({"error": "User is not a student"}, status=403)

        student_units = StudentUnit.objects.filter(student=student, status='registered')
        unit_ids = [su.unit.id for su in student_units]
        exams = Exam.objects.filter(
            unit_id__in=unit_ids
        ).select_related('unit', 'venue').order_by('date', 'start_time')

        data = []
        for exam in exams:
            data.append({
                'unit_code': exam.unit.code,
                'unit_name': exam.unit.name,
                'date': exam.date.isoformat(),
                'time': f"{exam.start_time.strftime('%H:%M')} – {exam.end_time.strftime('%H:%M')}",
                'venue': exam.venue.name if exam.venue else "TBA",
                'duration': exam.duration_minutes,
                'seat': exam.seat_number,
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class StudentMaterialsView(APIView):
    """
    Return teaching materials for units the student is enrolled in.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            student = Student.objects.get(user=request.user)
        except Student.DoesNotExist:
            return Response({"error": "User is not a student"}, status=403)

        student_units = StudentUnit.objects.filter(student=student, status='registered')
        unit_ids = [su.unit.id for su in student_units]
        materials = Material.objects.filter(
            unit_id__in=unit_ids, is_active=True
        ).select_related('unit', 'lecturer', 'lecturer__user').order_by('-uploaded_at')

        data = []
        for m in materials:
            data.append({
                'id': m.id,
                'title': m.title,
                'type': m.material_type,
                'description': m.description,
                'file_url': m.file_url,
                'uploaded_at': m.uploaded_at.isoformat(),
                'unit_code': m.unit.code,
                'lecturer': m.lecturer.user.get_full_name() if m.lecturer else "Unknown",
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class NoticesView(APIView):
    """
    Return recent active notices/announcements.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notices = Notice.objects.filter(
            is_active=True
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
        ).order_by('-created_at')[:10]

        data = []
        for notice in notices:
            data.append({
                'id': notice.id,
                'notice_id': str(notice.notice_id),
                'title': notice.title,
                'message': notice.content,
                'notice_type': notice.notice_type,
                'important': notice.important,
                'created_at': notice.created_at.isoformat(),
                'time_ago': self.get_time_ago(notice.created_at)
            })

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def get_time_ago(self, dt):
        delta = timezone.now() - dt
        if delta.days > 7:
            return dt.strftime('%b %d')
        elif delta.days >= 1:
            return f"{delta.days}d ago"
        elif delta.seconds >= 3600:
            return f"{delta.seconds // 3600}h ago"
        elif delta.seconds >= 60:
            return f"{delta.seconds // 60}m ago"
        else:
            return "just now"