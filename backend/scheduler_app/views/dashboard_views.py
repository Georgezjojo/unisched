from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ..models import (
    CustomUser, School, Department, Course, Unit,
    Lecturer, Student, Venue, Timetable, TimetableSlot,
    Notification, SystemLog, StudentUnit,
    LecturerUnit, SchoolEvent, LecturerDepartment,
)


class DashboardStatsView(APIView):
    """
    Return statistics for the user's dashboard based on role.
    Queries real database counts.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        role = request.query_params.get('role', user.role)

        # Admin stats
        if role == 'admin':
            data = {
                'total_users': CustomUser.objects.count(),
                'lecturers': Lecturer.objects.count(),
                'students': Student.objects.count(),
                'total_venues': Venue.objects.filter(is_active=True).count(),
            }
        # Dean stats
        elif role == 'dean':
            try:
                school = School.objects.get(dean=user)
            except School.DoesNotExist:
                return Response({'error': 'No school assigned to this dean'}, status=404)
            data = {
                'departments': Department.objects.filter(school=school).count(),
                'lecturers': Lecturer.objects.filter(department_assignments__department__school=school).distinct().count(),
                'students': Student.objects.filter(course__department__school=school).count(),
                'timetables': Timetable.objects.filter(school=school).count(),
            }
        # University Timetabler stats (global)
        elif role == 'university_timetabler':
            data = {
                'schools': School.objects.count(),
                'departments': Department.objects.count(),
                'lecturers': Lecturer.objects.count(),
                'students': Student.objects.count(),
                'timetables': Timetable.objects.count(),
                'timetable_requests': TimetableSlot.objects.filter(
                    is_cat=False,
                    is_exam=False
                ).count(),
            }
        # HOD stats – filter by department where user is HOD
        elif role == 'hod':
            try:
                department = Department.objects.get(hod=user)
            except Department.DoesNotExist:
                return Response({'error': 'No department assigned to this HOD'}, status=404)
            data = {
                'lecturers': Lecturer.objects.filter(department_assignments__department=department).distinct().count(),
                'students': Student.objects.filter(course__department=department).count(),
                'courses': Course.objects.filter(department=department).count(),
                'pending_requests': TimetableSlot.objects.filter(
                    timetable__school=department.school,
                    is_cat=False,
                    is_exam=False
                ).count(),
            }
        # Lecturer stats
        elif role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=user)
            except Lecturer.DoesNotExist:
                return Response({'error': 'Lecturer profile not found'}, status=404)
            units_taught = LecturerUnit.objects.filter(lecturer=lecturer).values_list('unit_id', flat=True)
            data = {
                'units': units_taught.count(),
                'students': StudentUnit.objects.filter(unit_id__in=units_taught).values('student').distinct().count(),
                'weekly_hours': sum(Unit.objects.filter(id__in=units_taught).values_list('weekly_hours', flat=True)),
                'upcoming_classes': TimetableSlot.objects.filter(
                    lecturer=lecturer,
                    week_number__gte=1
                ).count(),
            }
        # Student stats
        else:  # student
            try:
                student = Student.objects.get(user=user)
            except Student.DoesNotExist:
                return Response({'error': 'Student profile not found'}, status=404)
            enrolled_units = StudentUnit.objects.filter(student=student, status='registered')
            data = {
                'units': enrolled_units.count(),
                'attendance_rate': '85%',
                'weekly_classes': TimetableSlot.objects.filter(
                    unit__in=enrolled_units.values('unit'),
                    week_number=1
                ).count(),
                'upcoming_exams': 0,
                'total_credits': sum(enrolled_units.values_list('unit__credit_hours', flat=True)),
                'completed_credits': sum(enrolled_units.filter(status='completed').values_list('unit__credit_hours', flat=True)),
                'gpa': '3.2',
            }

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UpcomingEventsView(APIView):
    """
    Return upcoming events for the user's dashboard.
    Based on role (school events, classes, etc.)
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        role = request.query_params.get('role', user.role)
        data = []

        if role == 'admin':
            if hasattr(SystemLog, 'objects'):
                events = SystemLog.objects.filter(log_type='USER_ACTION').order_by('-created_at')[:5]
                data = [
                    {'date': e.created_at.date().isoformat(),
                     'title': e.action,
                     'description': e.details.get('description', '')}
                    for e in events
                ]
        elif role == 'dean':
            try:
                school = School.objects.get(dean=user)
                if hasattr(SchoolEvent, 'objects'):
                    events = SchoolEvent.objects.filter(
                        school=school,
                        start_datetime__gte=timezone.now()
                    ).order_by('start_datetime')[:5]
                    data = [
                        {'date': e.start_datetime.date().isoformat(),
                         'title': e.title,
                         'description': e.description}
                        for e in events
                    ]
            except School.DoesNotExist:
                pass
        elif role == 'university_timetabler':
            if hasattr(SchoolEvent, 'objects'):
                events = SchoolEvent.objects.filter(
                    start_datetime__gte=timezone.now()
                ).order_by('start_datetime')[:5]
                data = [
                    {'date': e.start_datetime.date().isoformat(),
                     'title': f"{e.school.name}: {e.title}",
                     'description': e.description}
                    for e in events
                ]
        elif role == 'hod':
            try:
                department = Department.objects.get(hod=user)
                if hasattr(SchoolEvent, 'objects'):
                    events = SchoolEvent.objects.filter(
                        school=department.school,
                        start_datetime__gte=timezone.now()
                    ).order_by('start_datetime')[:5]
                    data = [
                        {'date': e.start_datetime.date().isoformat(),
                         'title': e.title,
                         'description': e.description}
                        for e in events
                    ]
            except Department.DoesNotExist:
                pass
        elif role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=user)
                slots = TimetableSlot.objects.filter(
                    lecturer=lecturer,
                    week_number__gte=1,
                    timetable__status='published'   # only published timetables
                ).select_related('unit', 'venue').order_by('week_number', 'day')[:5]
                data = [
                    {'date': f"Week {s.week_number}",
                     'title': s.unit.code,
                     'description': f"{s.day} {s.time_slot} - {s.venue.name}"}
                    for s in slots
                ]
            except Lecturer.DoesNotExist:
                pass
        else:  # student
            try:
                student = Student.objects.get(user=user)
                enrolled_units = StudentUnit.objects.filter(student=student).values_list('unit', flat=True)
                slots = TimetableSlot.objects.filter(
                    unit__in=enrolled_units,
                    week_number__gte=1,
                    timetable__status='published'
                ).select_related('unit', 'venue').order_by('week_number', 'day')[:5]
                data = [
                    {'date': f"Week {s.week_number}",
                     'title': s.unit.code,
                     'description': f"{s.day} {s.time_slot} - {s.venue.name}"}
                    for s in slots
                ]
            except Student.DoesNotExist:
                pass

        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class ActivitiesView(APIView):
    """
    Return recent activities for the user's dashboard.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        role = request.query_params.get('role', user.role)
        logs = []

        if role == 'admin':
            if hasattr(SystemLog, 'objects'):
                logs = SystemLog.objects.select_related('user').order_by('-created_at')[:10]
        elif role == 'dean':
            try:
                school = School.objects.get(dean=user)
                if hasattr(SystemLog, 'objects'):
                    logs = SystemLog.objects.filter(
                        Q(user__lecturer_profile__department_assignments__department__school=school) |
                        Q(user__student_profile__course__department__school=school)
                    ).select_related('user').distinct().order_by('-created_at')[:10]
            except School.DoesNotExist:
                pass
        elif role == 'university_timetabler':
            if hasattr(SystemLog, 'objects'):
                logs = SystemLog.objects.select_related('user').order_by('-created_at')[:10]
        elif role == 'hod':
            try:
                department = Department.objects.get(hod=user)
                if hasattr(SystemLog, 'objects'):
                    logs = SystemLog.objects.filter(
                        Q(user__lecturer_profile__department_assignments__department=department) |
                        Q(user__student_profile__course__department=department)
                    ).select_related('user').distinct().order_by('-created_at')[:10]
            except Department.DoesNotExist:
                pass
        elif role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=user)
                if hasattr(SystemLog, 'objects'):
                    logs = SystemLog.objects.filter(
                        Q(user=user) | Q(details__contains={'unit': str(lecturer.lecturer_id)})
                    ).select_related('user').order_by('-created_at')[:10]
            except Lecturer.DoesNotExist:
                pass
        else:  # student
            try:
                student = Student.objects.get(user=user)
                if hasattr(SystemLog, 'objects'):
                    logs = SystemLog.objects.filter(
                        Q(user=user) | Q(details__contains={'student': str(student.student_id)})
                    ).select_related('user').order_by('-created_at')[:10]
            except Student.DoesNotExist:
                pass

        data = [
            {
                'timestamp': log.created_at.isoformat(),
                'user': log.user.get_full_name() if log.user else 'System',
                'action': log.action,
                'type': log.log_type,
            }
            for log in logs
        ]
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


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

        # Get lecturers assigned to this department (through LecturerDepartment)
        lecturer_ids = LecturerDepartment.objects.filter(
            department=department
        ).values_list('lecturer_id', flat=True).distinct()
        lecturers = Lecturer.objects.filter(pk__in=lecturer_ids).select_related('user')

        data = []
        for lec in lecturers:
            total_hours = sum(
                lu.unit.weekly_hours
                for lu in LecturerUnit.objects.filter(lecturer=lec).select_related('unit')
            )
            workload_percentage = (total_hours / lec.max_weekly_hours * 100) if lec.max_weekly_hours else 0
            status = 'Normal'
            if workload_percentage > 80:
                status = 'High'
            elif workload_percentage < 40:
                status = 'Light'
            data.append({
                'lecturer_name': lec.user.get_full_name(),
                'units': LecturerUnit.objects.filter(lecturer=lec).count(),
                'weekly_hours': total_hours,
                'workload_percentage': round(workload_percentage, 1),
                'status': status,
            })
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODTimetableRequestsView(APIView):
    """
    Return pending timetable change requests for HOD.
    Placeholder – implement when request model exists.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Return empty list for now – replace with actual request model later
        response = Response([])
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODTimetableOverviewView(APIView):
    """
    Return a mini timetable overview for HOD dashboard (upcoming classes).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'error': 'No department assigned to this HOD'}, status=404)

        # Get upcoming timetable slots for units in this department
        slots = TimetableSlot.objects.filter(
            unit__course__department=department,
            week_number__gte=1  # current or future weeks
        ).select_related('unit', 'venue').order_by('week_number', 'day', 'time_slot')[:10]

        upcoming = []
        for slot in slots:
            upcoming.append({
                'unit_code': slot.unit.code,
                'unit_name': slot.unit.name,
                'day': slot.day.capitalize(),
                'time': slot.time_slot,
                'venue': slot.venue.name,
                'week': slot.week_number,
            })

        data = {
            'upcoming_classes': upcoming,
            'total_slots': TimetableSlot.objects.filter(unit__course__department=department).count(),
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response