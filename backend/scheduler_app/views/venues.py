from rest_framework import generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
import django_filters
from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Q
from ..models import *
from ..serializers import *
from .permissions import *

class VenueFilter(django_filters.FilterSet):
    school = django_filters.UUIDFilter(field_name='school__school_id')
    venue_type = django_filters.CharFilter()
    min_capacity = django_filters.NumberFilter(field_name='capacity', lookup_expr='gte')
    max_capacity = django_filters.NumberFilter(field_name='capacity', lookup_expr='lte')
    
    class Meta:
        model = Venue
        fields = ['school', 'venue_type', 'is_active']

class VenueListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = VenueSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = VenueFilter
    
    def get_queryset(self):
        user = self.request.user
        school = None

        if user.role in ['university_timetabler', 'hod', 'lecturer', 'student', 'dean']:
            try:
                if user.role == 'student':
                    student = Student.objects.get(user=user)
                    school = student.course.department.school
                elif user.role == 'lecturer':
                    lecturer = Lecturer.objects.get(user=user)
                    # Use primary department's school, or first department assignment if primary not set
                    primary = lecturer.primary_department()
                    if primary:
                        school = primary.school
                    else:
                        first_dept = lecturer.departments.first()
                        if first_dept:
                            school = first_dept.school
                elif user.role == 'hod':
                    department = Department.objects.filter(hod=user).first()
                    school = department.school if department else None
                elif user.role == 'university_timetabler':
                    # University timetabler sees all active venues (global access)
                    return Venue.objects.filter(is_active=True)
                elif user.role == 'dean':
                    school = user.dean_of.first()  # get the school where this user is dean
                
                if school:
                    # Show venues from user's school OR shared venues
                    return Venue.objects.filter(
                        Q(school=school) | Q(is_shared=True),
                        is_active=True
                    )
            except (Student.DoesNotExist, Lecturer.DoesNotExist):
                pass
        
        # Admin and others see all active venues
        return Venue.objects.filter(is_active=True)

class VenueCreateView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    serializer_class = VenueSerializer

class VenueDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    lookup_field = 'pk'

class VenueUpdateView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    lookup_field = 'pk'

class VenueDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = Venue.objects.all()
    serializer_class = VenueSerializer
    lookup_field = 'pk'

class CheckAvailabilityView(APIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    
    def post(self, request):
        venue_id = request.data.get('venue_id')
        day = request.data.get('day')
        time_slot = request.data.get('time_slot')
        week_number = request.data.get('week_number')
        
        if not all([venue_id, day, time_slot, week_number]):
            return Response({
                'success': False,
                'message': 'venue_id, day, time_slot, and week_number are required'
            }, status=400)
        
        try:
            venue = Venue.objects.get(venue_id=venue_id)
            
            # Check timetable slots
            timetable_conflict = TimetableSlot.objects.filter(
                venue=venue,
                day=day,
                time_slot=time_slot,
                week_number=week_number
            ).exists()
            
            # Check school events (using week number approximation)
            event_conflict = SchoolEvent.objects.filter(
                venue=venue,
                start_datetime__week=week_number
            ).exists()
            
            is_available = not (timetable_conflict or event_conflict)
            
            conflicts = []
            if timetable_conflict:
                conflicts.append('Timetable booking')
            if event_conflict:
                conflicts.append('School event')
            
            return Response({
                'success': True,
                'available': is_available,
                'conflicts': conflicts,
                'venue': {
                    'name': venue.name,
                    'capacity': venue.capacity,
                    'type': venue.venue_type
                }
            })
            
        except Venue.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Venue not found'
            }, status=404)

class FindAlternativeVenueView(APIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    
    def post(self, request):
        original_venue_id = request.data.get('venue_id')
        day = request.data.get('day')
        time_slot = request.data.get('time_slot')
        week_number = request.data.get('week_number')
        required_capacity = request.data.get('required_capacity', 30)
        
        if not all([original_venue_id, day, time_slot, week_number]):
            return Response({
                'success': False,
                'message': 'venue_id, day, time_slot, and week_number are required'
            }, status=400)
        
        try:
            original_venue = Venue.objects.get(venue_id=original_venue_id)
            school = original_venue.school
            
            # Find alternative venues: either in the same school OR shared, active, with sufficient capacity
            alternative_venues = Venue.objects.filter(
                capacity__gte=required_capacity,
                is_active=True
            ).exclude(venue_id=original_venue_id).filter(
                Q(school=school) | Q(is_shared=True)
            )
            
            available_venues = []
            
            for venue in alternative_venues:
                # Check availability
                timetable_conflict = TimetableSlot.objects.filter(
                    venue=venue,
                    day=day,
                    time_slot=time_slot,
                    week_number=week_number
                ).exists()
                
                event_conflict = SchoolEvent.objects.filter(
                    venue=venue,
                    start_datetime__week=week_number
                ).exists()
                
                if not (timetable_conflict or event_conflict):
                    available_venues.append({
                        'venue_id': str(venue.venue_id),
                        'name': venue.name,
                        'capacity': venue.capacity,
                        'venue_type': venue.venue_type,
                        'location': venue.location,
                        'facilities': venue.facilities
                    })
            
            return Response({
                'success': True,
                'original_venue': original_venue.name,
                'required_capacity': required_capacity,
                'available_venues': available_venues,
                'total_available': len(available_venues)
            })
            
        except Venue.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Venue not found'
            }, status=404)

class VenueEventsView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        venue_id = request.query_params.get('venue_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        if not venue_id:
            return Response({
                'success': False,
                'message': 'venue_id is required'
            }, status=400)
        
        try:
            venue = Venue.objects.get(venue_id=venue_id)
            
            # Get school events for this venue
            events_query = SchoolEvent.objects.filter(venue=venue)
            
            if start_date:
                try:
                    # Parse and make aware
                    dt_naive = datetime.fromisoformat(start_date.replace('Z', '+00:00'))
                    dt_aware = timezone.make_aware(dt_naive, timezone.get_current_timezone())
                    events_query = events_query.filter(start_datetime__gte=dt_aware)
                except ValueError:
                    pass
            
            if end_date:
                try:
                    dt_naive = datetime.fromisoformat(end_date.replace('Z', '+00:00'))
                    dt_aware = timezone.make_aware(dt_naive, timezone.get_current_timezone())
                    events_query = events_query.filter(end_datetime__lte=dt_aware)
                except ValueError:
                    pass
            
            events = events_query.order_by('start_datetime')
            serializer = SchoolEventSerializer(events, many=True)
            
            # Get timetable slots for this venue
            timetable_slots = TimetableSlot.objects.filter(venue=venue).select_related(
                'unit', 'lecturer', 'timetable'
            )
            
            slot_data = []
            for slot in timetable_slots:
                slot_data.append({
                    'slot_id': str(slot.slot_id),
                    'unit': slot.unit.name,
                    'lecturer': slot.lecturer.user.get_full_name(),
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'week_number': slot.week_number,
                    'is_cat': slot.is_cat,
                    'is_exam': slot.is_exam
                })
            
            return Response({
                'success': True,
                'venue': venue.name,
                'events': serializer.data,
                'timetable_slots': slot_data
            })
            
        except Venue.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Venue not found'
            }, status=404)

class CreateVenueEventView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def post(self, request):
        venue_id = request.data.get('venue_id')
        
        if not venue_id:
            return Response({
                'success': False,
                'message': 'venue_id is required'
            }, status=400)
        
        try:
            venue = Venue.objects.get(venue_id=venue_id)
            
            # Check venue availability
            start_datetime = request.data.get('start_datetime')
            end_datetime = request.data.get('end_datetime')
            
            if not start_datetime or not end_datetime:
                return Response({
                    'success': False,
                    'message': 'start_datetime and end_datetime are required'
                }, status=400)
            
            # Parse and make aware
            try:
                start_naive = datetime.fromisoformat(start_datetime.replace('Z', '+00:00'))
                start_dt = timezone.make_aware(start_naive, timezone.get_current_timezone())
                
                end_naive = datetime.fromisoformat(end_datetime.replace('Z', '+00:00'))
                end_dt = timezone.make_aware(end_naive, timezone.get_current_timezone())
            except ValueError:
                return Response({
                    'success': False,
                    'message': 'Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)'
                }, status=400)
            
            # Check for conflicts
            week_number = start_dt.isocalendar()[1]
            day = start_dt.strftime('%A').lower()
            
            # Check timetable conflicts
            timetable_conflict = TimetableSlot.objects.filter(
                venue=venue,
                week_number=week_number,
                day=day
            ).exists()
            
            if timetable_conflict:
                return Response({
                    'success': False,
                    'message': 'Venue is booked for classes during this time'
                }, status=400)
            
            # Create the event
            event_data = request.data.copy()
            event_data['venue'] = venue_id
            event_data['school'] = str(venue.school.school_id)
            event_data['organizer'] = str(request.user.user_id)
            
            serializer = SchoolEventSerializer(data=event_data)
            
            if serializer.is_valid():
                serializer.save()
                
                return Response({
                    'success': True,
                    'message': 'Event created successfully',
                    'event': serializer.data
                })
            
            return Response({
                'success': False,
                'message': 'Invalid data',
                'errors': serializer.errors
            }, status=400)
            
        except Venue.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Venue not found'
            }, status=404)

class VenueUtilizationView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        school_id = request.query_params.get('school_id')
        start_week = request.query_params.get('start_week', 1)
        end_week = request.query_params.get('end_week', 14)
        
        try:
            start_week = int(start_week)
            end_week = int(end_week)
        except ValueError:
            return Response({
                'success': False,
                'message': 'start_week and end_week must be numbers'
            }, status=400)
        
        # Get venues – if school_id is provided, include venues from that school OR shared venues
        venues_query = Venue.objects.filter(is_active=True)
        if school_id:
            try:
                school = School.objects.get(school_id=school_id)
                venues_query = venues_query.filter(
                    Q(school=school) | Q(is_shared=True)
                )
            except School.DoesNotExist:
                pass
        else:
            venues_query = Venue.objects.filter(is_active=True)
        
        venues = venues_query.order_by('name')
        
        utilization_data = []
        
        for venue in venues:
            # Count timetable slots for this venue in the specified weeks
            slot_count = TimetableSlot.objects.filter(
                venue=venue,
                week_number__gte=start_week,
                week_number__lte=end_week
            ).count()
            
            # Calculate maximum possible slots (5 days × 6 time slots × number of weeks)
            max_slots = 5 * 6 * (end_week - start_week + 1)
            
            if max_slots > 0:
                utilization_rate = (slot_count / max_slots) * 100
            else:
                utilization_rate = 0
            
            # Get school events
            event_count = SchoolEvent.objects.filter(
                venue=venue,
                start_datetime__week__gte=start_week,
                start_datetime__week__lte=end_week
            ).count()
            
            utilization_data.append({
                'venue_id': str(venue.venue_id),
                'name': venue.name,
                'capacity': venue.capacity,
                'venue_type': venue.venue_type,
                'timetable_slots': slot_count,
                'school_events': event_count,
                'total_bookings': slot_count + event_count,
                'utilization_rate': round(utilization_rate, 2)
            })
        
        # Sort by utilization rate (highest first)
        utilization_data.sort(key=lambda x: x['utilization_rate'], reverse=True)
        
        return Response({
            'success': True,
            'period': f'Weeks {start_week}-{end_week}',
            'total_venues': len(utilization_data),
            'utilization_data': utilization_data
        })

class VenueCapacityView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        school_id = request.query_params.get('school_id')
        
        # Get venues – if school_id is provided, include venues from that school OR shared venues
        venues_query = Venue.objects.filter(is_active=True)
        if school_id:
            try:
                school = School.objects.get(school_id=school_id)
                venues_query = venues_query.filter(
                    Q(school=school) | Q(is_shared=True)
                )
            except School.DoesNotExist:
                pass
        else:
            venues_query = Venue.objects.filter(is_active=True)
        
        venues = venues_query.order_by('capacity')
        
        capacity_data = {
            'small': {'capacity_range': '1-50', 'venues': [], 'count': 0},
            'medium': {'capacity_range': '51-100', 'venues': [], 'count': 0},
            'large': {'capacity_range': '101-200', 'venues': [], 'count': 0},
            'very_large': {'capacity_range': '201+', 'venues': [], 'count': 0}
        }
        
        for venue in venues:
            venue_info = {
                'venue_id': str(venue.venue_id),
                'name': venue.name,
                'capacity': venue.capacity,
                'venue_type': venue.venue_type,
                'location': venue.location
            }
            
            if venue.capacity <= 50:
                capacity_data['small']['venues'].append(venue_info)
                capacity_data['small']['count'] += 1
            elif venue.capacity <= 100:
                capacity_data['medium']['venues'].append(venue_info)
                capacity_data['medium']['count'] += 1
            elif venue.capacity <= 200:
                capacity_data['large']['venues'].append(venue_info)
                capacity_data['large']['count'] += 1
            else:
                capacity_data['very_large']['venues'].append(venue_info)
                capacity_data['very_large']['count'] += 1
        
        total_venues = sum(category['count'] for category in capacity_data.values())
        
        return Response({
            'success': True,
            'total_venues': total_venues,
            'capacity_distribution': capacity_data
        })