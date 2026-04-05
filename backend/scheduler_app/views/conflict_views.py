# backend/scheduler_app/views/conflict_views.py

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q

from ..models import Timetable, TimetableSlot, Venue, Unit, StudentUnit, Lecturer
from ..ai_scheduler.constraint_solver import ConstraintSolver
from .permissions import CanGenerateTimetable


class CheckConflictsView(APIView):
    """
    Detects venue and lecturer conflicts in a timetable.
    """
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request):
        timetable_id = request.data.get('timetable_id')
        if not timetable_id:
            return Response({
                'success': False,
                'message': 'Timetable ID is required'
            }, status=400)

        try:
            timetable = Timetable.objects.get(timetable_id=timetable_id)
            slots = TimetableSlot.objects.filter(timetable=timetable)
            conflicts = self.find_conflicts(slots)
            return Response({
                'success': True,
                'conflicts': conflicts,
                'total_conflicts': len(conflicts)
            })
        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=404)

    def find_conflicts(self, slots):
        conflicts = []
        venue_bookings = {}
        lecturer_bookings = {}

        for slot in slots:
            venue_key = (slot.venue, slot.day, slot.time_slot, slot.week_number)
            if venue_key in venue_bookings:
                conflicts.append({
                    'type': 'venue_conflict',
                    'message': f'Venue {slot.venue.name} double booked on {slot.day} {slot.time_slot} week {slot.week_number}',
                    'slot1': str(venue_bookings[venue_key].slot_id),
                    'slot2': str(slot.slot_id)
                })
            else:
                venue_bookings[venue_key] = slot

            lecturer_key = (slot.lecturer, slot.day, slot.time_slot, slot.week_number)
            if lecturer_key in lecturer_bookings:
                conflicts.append({
                    'type': 'lecturer_conflict',
                    'message': f'Lecturer {slot.lecturer.user.get_full_name()} double booked on {slot.day} {slot.time_slot} week {slot.week_number}',
                    'slot1': str(lecturer_bookings[lecturer_key].slot_id),
                    'slot2': str(slot.slot_id)
                })
            else:
                lecturer_bookings[lecturer_key] = slot

        return conflicts


class ResolveConflictsView(APIView):
    """
    Attempts to automatically resolve conflicts in a timetable using the constraint solver.
    """
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request):
        timetable_id = request.data.get('timetable_id')
        if not timetable_id:
            return Response({
                'success': False,
                'message': 'Timetable ID is required'
            }, status=400)

        try:
            timetable = Timetable.objects.get(timetable_id=timetable_id)
            slots = TimetableSlot.objects.filter(timetable=timetable)

            constraint_solver = ConstraintSolver()

            slots_data = []
            for slot in slots:
                slots_data.append({
                    'slot_id': str(slot.slot_id),
                    'unit_id': str(slot.unit.unit_id),
                    'lecturer_id': str(slot.lecturer.lecturer_id),
                    'venue_id': str(slot.venue.venue_id),
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'week_number': slot.week_number,
                    'required_capacity': 30
                })

            constraints_data = self.get_constraints_data(timetable)
            valid_slots, conflicts = constraint_solver.apply_constraints(
                slots_data, constraints_data
            )

            resolved_count = 0
            for conflict in conflicts:
                if conflict.get('resolved'):
                    slot_data = conflict['slot']
                    try:
                        slot = TimetableSlot.objects.get(slot_id=slot_data['slot_id'])
                        if 'venue_id' in slot_data:
                            new_venue = Venue.objects.get(venue_id=slot_data['venue_id'])
                            slot.venue = new_venue
                            slot.save()
                            resolved_count += 1
                    except (TimetableSlot.DoesNotExist, Venue.DoesNotExist):
                        pass

            return Response({
                'success': True,
                'message': f'Resolved {resolved_count} conflicts',
                'resolved': resolved_count,
                'remaining_conflicts': len([c for c in conflicts if not c.get('resolved')])
            })

        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=404)

    def get_constraints_data(self, timetable):
        unit_ids = TimetableSlot.objects.filter(
            timetable=timetable
        ).values_list('unit_id', flat=True).distinct()
        units = Unit.objects.filter(unit_id__in=unit_ids)
        lecturers = Lecturer.objects.all()
        venues = Venue.objects.filter(
            Q(school=timetable.school) | Q(is_shared=True),
            is_active=True
        )

        return {
            'units': [
                {
                    'unit_id': str(u.unit_id),
                    'expected_students': StudentUnit.objects.filter(unit=u).count()
                }
                for u in units
            ],
            'lecturers': [
                {
                    'lecturer_id': str(l.lecturer_id),
                    'max_weekly_hours': l.max_weekly_hours
                }
                for l in lecturers
            ],
            'venues': [
                {
                    'venue_id': str(v.venue_id),
                    'capacity': v.capacity,
                    'name': v.name
                }
                for v in venues
            ]
        }