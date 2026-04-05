# backend/scheduler_app/views/university_timetabler_views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, Q, Prefetch
from django.shortcuts import get_object_or_404
from datetime import datetime, timedelta
import random
import logging

from ..models import (
    School, Department, Lecturer, Student, Timetable, TimetableSlot,
    TimetableConstraint, Venue, Notification
)
from ..serializers import (
    SchoolSerializer, DepartmentSerializer, TimetableSerializer,
    VenueSerializer, NotificationSerializer
)
from .permissions import IsUniversityTimetabler

logger = logging.getLogger(__name__)

# Optional: import the Celery task if available
try:
    from ..tasks import generate_exam_timetable_task
except ImportError:
    generate_exam_timetable_task = None


class UniversityTimetablerDashboardView(APIView):
    """
    Returns overall statistics for the university timetabler dashboard.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        data = {
            'schools': School.objects.count(),
            'departments': Department.objects.count(),
            'lecturers': Lecturer.objects.count(),
            'students': Student.objects.count(),
            'timetables': Timetable.objects.count(),
            'timetable_requests': 0,
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UniversityTimetablerSchoolsView(APIView):
    """
    List all schools with their dean information.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        schools = School.objects.select_related('dean').order_by('name')
        serializer = SchoolSerializer(schools, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UniversityTimetablerDepartmentsView(APIView):
    """
    List all departments with school and HOD details.
    Returns explicit fields including school name to ensure frontend displays correctly.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        departments = Department.objects.select_related('school', 'hod').prefetch_related('hod__user').order_by('name')
        data = []
        for dept in departments:
            hod_name = None
            if dept.hod:
                hod_name = dept.hod.get_full_name() if hasattr(dept.hod, 'get_full_name') else dept.hod.email
            data.append({
                'id': dept.id,
                'name': dept.name,
                'code': dept.code,
                'school': {
                    'id': dept.school.id if dept.school else None,
                    'name': dept.school.name if dept.school else 'N/A'
                },
                'hod': {
                    'id': dept.hod.id if dept.hod else None,
                    'full_name': hod_name or 'Not assigned'
                },
                'lecturer_count': dept.lecturer_assignments.count(),
                'student_count': Student.objects.filter(course__department=dept).count()
            })
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UniversityTimetablerTimetablesView(APIView):
    """
    List all timetables.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        timetables = Timetable.objects.select_related('school', 'generated_by').order_by('-generated_at')
        serializer = TimetableSerializer(timetables, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UniversityTimetablerRequestsView(APIView):
    """
    Placeholder for timetable change requests.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        data = [
            {
                'id': 1,
                'type': 'time_change',
                'unit': 'CSC101',
                'requester': 'Dr. Smith',
                'reason': 'Conflict with another class',
                'status': 'pending',
                'created_at': (datetime.now() - timedelta(days=2)).isoformat()
            },
            {
                'id': 2,
                'type': 'venue_change',
                'unit': 'CSC201',
                'requester': 'Prof. Johnson',
                'reason': 'Lab booked',
                'status': 'pending',
                'created_at': (datetime.now() - timedelta(hours=5)).isoformat()
            }
        ]
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def post(self, request):
        return Response({'detail': 'Request submitted (mock)'}, status=201)


class UniversityTimetablerConflictsView(APIView):
    """
    Returns a list of venue conflicts (double-booked slots) across all published timetables.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        conflicts = []
        slots = TimetableSlot.objects.filter(
            timetable__status='published'
        ).select_related('venue', 'unit', 'lecturer', 'timetable')

        slot_groups = {}
        for slot in slots:
            if not slot.venue:
                continue
            key = (slot.venue_id, slot.day, slot.time_slot, slot.week_number)
            slot_groups.setdefault(key, []).append(slot)

        for key, group in slot_groups.items():
            if len(group) > 1:
                venue = group[0].venue.name
                day = group[0].day
                time_slot = group[0].time_slot
                week = group[0].week_number
                unit_codes = [s.unit.code for s in group]
                conflicts.append({
                    'id': random.randint(1, 10000),
                    'venue': venue,
                    'day': day.capitalize(),
                    'time': time_slot,
                    'week': week,
                    'units': unit_codes,
                })

        response = Response(conflicts)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UniversityTimetablerResolveConflictView(APIView):
    """
    Resolve a conflict by moving one of the conflicting slots to a different venue or time.
    Currently a placeholder; implement actual resolution logic as needed.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def post(self, request, conflict_id):
        option = request.data.get('option')
        alternative_venue_id = request.data.get('alternative_venue')

        if not option:
            return Response({'detail': 'Resolution option is required'}, status=400)

        return Response({
            'detail': f'Conflict resolved (mock) using option: {option}',
            'alternative_venue': alternative_venue_id
        }, status=200)


class UniversityTimetablerCheckVenueConflictsView(APIView):
    """
    Trigger a check for venue conflicts and return results (same as ConflictsView).
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        conflicts_view = UniversityTimetablerConflictsView()
        return conflicts_view.get(request)


class UniversityTimetablerVenuesView(APIView):
    """
    List all active venues for use in conflict resolution.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def get(self, request):
        venues = Venue.objects.filter(is_active=True).select_related('school').order_by('name')
        serializer = VenueSerializer(venues, many=True)
        response = Response(serializer.data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class GenerateExamTimetableView(APIView):
    """
    Generate an exam/CAT timetable.
    Accepts the same scope (university/school/department) as regular timetables,
    plus an exam_type (cat or exam) and date range.
    """
    permission_classes = [IsAuthenticated, IsUniversityTimetabler]

    def post(self, request):
        scope = request.data.get('scope_type')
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

        school_id = None
        department_id = None
        if scope == 'university':
            pass
        elif scope == 'school':
            school_id = request.data.get('school_id')
            if not school_id:
                return Response({'success': False, 'message': 'School ID required for school scope'}, status=400)
        elif scope == 'department':
            department_id = request.data.get('department_id')
            if not department_id:
                return Response({'success': False, 'message': 'Department ID required for department scope'}, status=400)
        else:
            return Response({'success': False, 'message': 'Invalid scope_type'}, status=400)

        payload = {
            'scope_type': scope,
            'school_id': school_id,
            'department_id': department_id,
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
                logger.error(f"Exam generation task failed: {e}")
                return Response({'success': False, 'message': f'Failed to start task: {str(e)}'}, status=500)
        else:
            return Response({'success': True, 'message': 'Exam generation request received (mock)'}, status=200)