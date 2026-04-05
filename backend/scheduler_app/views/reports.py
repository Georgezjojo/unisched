from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, Sum, Avg, Max, Min, Q, F, FloatField
from django.db.models.functions import Round
from django.utils import timezone
from datetime import datetime, timedelta
from ..models import *
from ..serializers import *
from .permissions import *

class DashboardStatsView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        user = request.user
        stats = {}
        
        if user.role == 'admin':
            stats = self.get_admin_stats()
        elif user.role == 'timetable_head':
            stats = self.get_timetable_head_stats()
        elif user.role == 'school_timetabler':
            stats = self.get_school_timetabler_stats(user)
        elif user.role == 'hod':
            stats = self.get_hod_stats(user)
        elif user.role == 'dean':
            stats = self.get_dean_stats(user)
        elif user.role == 'lecturer':
            stats = self.get_lecturer_stats(user)
        elif user.role == 'student':
            stats = self.get_student_stats(user)
        
        response = Response({
            'success': True,
            'user_role': user.role,
            'stats': stats
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response
    
    def get_admin_stats(self):
        today = timezone.now().date()
        week_ago = today - timedelta(days=7)
        
        return {
            'total_users': CustomUser.objects.count(),
            'total_students': Student.objects.count(),
            'total_lecturers': Lecturer.objects.count(),
            'total_schools': School.objects.count(),
            'total_departments': Department.objects.count(),
            'total_courses': Course.objects.count(),
            'total_units': Unit.objects.count(),
            'total_venues': Venue.objects.filter(is_active=True).count(),
            'total_timetables': Timetable.objects.count(),
            'published_timetables': Timetable.objects.filter(status='published').count(),
            'new_users_week': CustomUser.objects.filter(date_joined__gte=week_ago).count(),
            'active_timetables': Timetable.objects.filter(status='generated').count()
        }
    
    def get_timetable_head_stats(self):
        today = timezone.now()
        current_week = today.isocalendar()[1]
        
        return {
            'total_schools': School.objects.count(),
            'schools_with_timetables': Timetable.objects.values('school').distinct().count(),
            'timetables_this_semester': Timetable.objects.filter(
                generated_at__month=today.month
            ).count(),
            'conflicts_resolved': SystemLog.objects.filter(
                log_type='CONFLICT_RESOLUTION',
                created_at__gte=today - timedelta(days=30)
            ).count(),
            'notifications_sent': Notification.objects.filter(
                created_at__gte=today - timedelta(days=7)
            ).count(),
            'venue_utilization': self.calculate_venue_utilization()
        }
    
    def get_school_timetabler_stats(self, user):
        try:
            department = Department.objects.filter(timetabler=user).first()
            if not department:
                return {}
            
            school = department.school
            today = timezone.now()
            
            return {
                'school_name': school.name,
                'total_departments': Department.objects.filter(school=school).count(),
                'total_courses': Course.objects.filter(department__school=school).count(),
                'total_lecturers': Lecturer.objects.filter(departments__school=school).distinct().count(),
                'total_students': Student.objects.filter(course__department__school=school).count(),
                'school_timetables': Timetable.objects.filter(school=school).count(),
                'active_venues': Venue.objects.filter(
                    Q(school=school) | Q(is_shared=True),
                    is_active=True
                ).count(),
                'upcoming_events': SchoolEvent.objects.filter(
                    school=school,
                    start_datetime__gte=today
                ).count()
            }
        except:
            return {}
    
    def get_hod_stats(self, user):
        try:
            department = Department.objects.filter(hod=user).first()
            if not department:
                return {}
            
            return {
                'department_name': department.name,
                'total_courses': Course.objects.filter(department=department).count(),
                'total_lecturers': Lecturer.objects.filter(departments=department).distinct().count(),
                'total_students': Student.objects.filter(course__department=department).count(),
                'total_units': Unit.objects.filter(course__department=department).count(),
                'lecturer_workload': self.get_department_workload(department),
                'student_enrollment': Student.objects.filter(
                    course__department=department
                ).count()
            }
        except:
            return {}
    
    def get_dean_stats(self, user):
        """NEW: stats for dean"""
        try:
            school = user.dean_of.first()
            if not school:
                return {}
            
            today = timezone.now()
            
            return {
                'school_name': school.name,
                'total_departments': Department.objects.filter(school=school).count(),
                'total_courses': Course.objects.filter(department__school=school).count(),
                'total_lecturers': Lecturer.objects.filter(departments__school=school).distinct().count(),
                'total_students': Student.objects.filter(course__department__school=school).count(),
                'total_timetables': Timetable.objects.filter(school=school).count(),
                'active_venues': Venue.objects.filter(
                    Q(school=school) | Q(is_shared=True),
                    is_active=True
                ).count(),
                'upcoming_events': SchoolEvent.objects.filter(
                    school=school,
                    start_datetime__gte=today
                ).count()
            }
        except:
            return {}
    
    def get_lecturer_stats(self, user):
        try:
            lecturer = Lecturer.objects.get(user=user)
            today = timezone.now()
            current_week = today.isocalendar()[1]
            
            # Get current timetable slots
            current_slots = TimetableSlot.objects.filter(
                lecturer=lecturer,
                week_number=current_week
            )
            
            # Get upcoming classes (next 7 days)
            upcoming_slots = TimetableSlot.objects.filter(
                lecturer=lecturer,
                week_number__gte=current_week,
                week_number__lte=current_week + 1
            ).count()
            
            # Get primary department name
            primary_dept = lecturer.primary_department()
            dept_name = primary_dept.name if primary_dept else "—"
            
            return {
                'lecturer_name': f"{user.first_name} {user.last_name}",
                'department': dept_name,
                'weekly_hours': sum(slot.unit.weekly_hours for slot in current_slots),
                'max_weekly_hours': lecturer.max_weekly_hours,
                'current_week_classes': current_slots.count(),
                'upcoming_classes': upcoming_slots,
                'units_assigned': LecturerUnit.objects.filter(lecturer=lecturer).count(),
                'notifications_unread': Notification.objects.filter(
                    user=user,
                    read=False
                ).count()
            }
        except Lecturer.DoesNotExist:
            return {}
    
    def get_student_stats(self, user):
        try:
            student = Student.objects.get(user=user)
            today = timezone.now()
            current_week = today.isocalendar()[1]
            
            # Get current semester units
            current_units = StudentUnit.objects.filter(
                student=student,
                unit__semester=student.current_semester
            ).count()
            
            # Get today's classes
            today_name = today.strftime('%A').lower()
            today_classes = TimetableSlot.objects.filter(
                timetable__school=student.course.department.school,
                timetable__status='published',
                unit__studentunit__student=student,
                day=today_name,
                week_number=current_week
            ).count()
            
            return {
                'student_name': f"{user.first_name} {user.last_name}",
                'registration_number': student.registration_number,
                'course': student.course.name,
                'year_of_study': student.year_of_study,
                'current_semester': student.current_semester,
                'current_units': current_units,
                'today_classes': today_classes,
                'notifications_unread': Notification.objects.filter(
                    user=user,
                    read=False
                ).count(),
                'upcoming_cats': self.get_upcoming_cats(student)
            }
        except Student.DoesNotExist:
            return {}
    
    def calculate_venue_utilization(self):
        venues = Venue.objects.filter(is_active=True)
        total_capacity = sum(venue.capacity for venue in venues)
        
        if total_capacity == 0:
            return 0
        
        # Calculate current utilization (simplified)
        current_week = timezone.now().isocalendar()[1]
        booked_slots = TimetableSlot.objects.filter(week_number=current_week).count()
        max_slots = venues.count() * 5 * 6  # venues × days × time slots
        
        if max_slots == 0:
            return 0
        
        return round((booked_slots / max_slots) * 100, 2)
    
    def get_department_workload(self, department):
        lecturers = Lecturer.objects.filter(departments=department).distinct()
        
        workload_data = []
        for lecturer in lecturers:
            slots = TimetableSlot.objects.filter(lecturer=lecturer)
            total_hours = sum(slot.unit.weekly_hours for slot in slots)
            
            workload_data.append({
                'lecturer_name': f"{lecturer.user.first_name} {lecturer.user.last_name}",
                'total_hours': total_hours,
                'max_hours': lecturer.max_weekly_hours,
                'utilization': round((total_hours / lecturer.max_weekly_hours) * 100, 2) if lecturer.max_weekly_hours > 0 else 0
            })
        
        return workload_data
    
    def get_upcoming_cats(self, student):
        current_week = timezone.now().isocalendar()[1]
        
        # CAT weeks are 6-7 and 9-10
        upcoming_cats = []
        
        if 6 <= current_week <= 7:
            cat_type = 'cat1'
            cat_weeks = [6, 7]
        elif 9 <= current_week <= 10:
            cat_type = 'cat2'
            cat_weeks = [9, 10]
        elif current_week < 6:
            cat_type = 'cat1'
            cat_weeks = [6, 7]
        elif current_week < 9:
            cat_type = 'cat2'
            cat_weeks = [9, 10]
        else:
            return []
        
        # Get CAT slots for student's units
        cat_slots = TimetableSlot.objects.filter(
            timetable__school=student.course.department.school,
            timetable__status='published',
            unit__studentunit__student=student,
            is_cat=True,
            cat_type=cat_type,
            week_number__in=cat_weeks
        ).select_related('unit')
        
        for slot in cat_slots:
            upcoming_cats.append({
                'unit': slot.unit.name,
                'week': slot.week_number,
                'day': slot.day,
                'time_slot': slot.time_slot,
                'venue': slot.venue.name
            })
        
        return upcoming_cats

class TimetableSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        timetable_id = request.query_params.get('timetable_id')
        
        if not timetable_id:
            return Response({
                'success': False,
                'message': 'timetable_id is required'
            }, status=400)
        
        try:
            timetable = Timetable.objects.get(timetable_id=timetable_id)
            slots = TimetableSlot.objects.filter(timetable=timetable)
            
            # Calculate statistics
            total_slots = slots.count()
            total_units = slots.values('unit').distinct().count()
            total_lecturers = slots.values('lecturer').distinct().count()
            total_venues = slots.values('venue').distinct().count()
            
            # Group by day
            slots_by_day = slots.values('day').annotate(count=Count('slot_id')).order_by('day')
            
            # Group by week
            slots_by_week = slots.values('week_number').annotate(count=Count('slot_id')).order_by('week_number')
            
            # Venue utilization
            venue_utilization = []
            venues = Venue.objects.filter(
                venue_id__in=slots.values_list('venue', flat=True).distinct()
            )
            
            for venue in venues:
                venue_slots = slots.filter(venue=venue).count()
                venue_utilization.append({
                    'venue': venue.name,
                    'capacity': venue.capacity,
                    'slots_booked': venue_slots,
                    'utilization_rate': round((venue_slots / (5 * 6 * 14)) * 100, 2)  # 5 days × 6 slots × 14 weeks
                })
            
            # Lecturer workload
            lecturer_workload = []
            lecturer_ids = slots.values_list('lecturer', flat=True).distinct()
            lecturers = Lecturer.objects.filter(lecturer_id__in=lecturer_ids)
            
            for lecturer in lecturers:
                lecturer_slots = slots.filter(lecturer=lecturer)
                total_hours = sum(slot.unit.weekly_hours for slot in lecturer_slots)
                
                lecturer_workload.append({
                    'lecturer': f"{lecturer.user.first_name} {lecturer.user.last_name}",
                    'slots': lecturer_slots.count(),
                    'total_hours': total_hours,
                    'max_hours': lecturer.max_weekly_hours,
                    'utilization': round((total_hours / lecturer.max_weekly_hours) * 100, 2) if lecturer.max_weekly_hours > 0 else 0
                })
            
            response = Response({
                'success': True,
                'timetable': {
                    'name': timetable.name,
                    'school': timetable.school.name,
                    'semester': timetable.semester,
                    'academic_year': timetable.academic_year,
                    'status': timetable.status,
                    'generated_at': timetable.generated_at
                },
                'summary': {
                    'total_slots': total_slots,
                    'total_units': total_units,
                    'total_lecturers': total_lecturers,
                    'total_venues': total_venues,
                    'slots_by_day': list(slots_by_day),
                    'slots_by_week': list(slots_by_week)
                },
                'venue_utilization': venue_utilization,
                'lecturer_workload': lecturer_workload
            })
            response['Cache-Control'] = 'private, max-age=60'
            return response
            
        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=404)

class ConflictReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        logs_query = SystemLog.objects.filter(log_type='CONFLICT_RESOLUTION')
        
        if start_date:
            try:
                start_date_obj = datetime.fromisoformat(start_date)
                logs_query = logs_query.filter(created_at__gte=start_date_obj)
            except ValueError:
                pass
        
        if end_date:
            try:
                end_date_obj = datetime.fromisoformat(end_date)
                logs_query = logs_query.filter(created_at__lte=end_date_obj)
            except ValueError:
                pass
        
        logs = logs_query.order_by('-created_at')
        
        conflict_types = {}
        for log in logs:
            conflict_type = log.details.get('conflict_type', 'unknown')
            if conflict_type not in conflict_types:
                conflict_types[conflict_type] = 0
            conflict_types[conflict_type] += 1
        
        response = Response({
            'success': True,
            'total_conflicts': logs.count(),
            'period': {
                'start_date': start_date,
                'end_date': end_date
            },
            'conflict_types': conflict_types,
            'recent_conflicts': [
                {
                    'id': str(log.log_id),
                    'timestamp': log.created_at,
                    'conflict_type': log.details.get('conflict_type'),
                    'resolved': log.details.get('resolved', False),
                    'details': log.details
                }
                for log in logs[:20]  # Last 20 conflicts
            ]
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response

class UtilizationReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        school_id = request.query_params.get('school_id')
        semester = request.query_params.get('semester')
        
        # Get timetables
        timetables_query = Timetable.objects.filter(status='published')
        
        if school_id:
            try:
                school = School.objects.get(school_id=school_id)
                timetables_query = timetables_query.filter(school=school)
            except School.DoesNotExist:
                pass
        
        if semester:
            timetables_query = timetables_query.filter(semester=semester)
        
        timetables = timetables_query.order_by('-generated_at')
        
        utilization_data = []
        
        for timetable in timetables:
            slots = TimetableSlot.objects.filter(timetable=timetable)
            
            # Calculate utilization metrics
            total_slots = slots.count()
            total_venues = slots.values('venue').distinct().count()
            total_lecturers = slots.values('lecturer').distinct().count()
            
            # Maximum possible slots (14 weeks × 5 days × 6 time slots)
            max_possible_slots = 14 * 5 * 6
            
            if max_possible_slots > 0:
                slot_utilization = (total_slots / max_possible_slots) * 100
            else:
                slot_utilization = 0
            
            # Venue capacity utilization
            venues = Venue.objects.filter(
                venue_id__in=slots.values_list('venue', flat=True).distinct()
            )
            
            total_capacity = sum(venue.capacity for venue in venues)
            avg_capacity_utilization = 0
            
            if venues.exists():
                # Calculate average capacity utilization
                capacity_utilizations = []
                for venue in venues:
                    venue_slots = slots.filter(venue=venue)
                    if venue_slots.exists():
                        # Assume average class size of 30 (this should be based on actual enrollment)
                        capacity_utilization = (30 / venue.capacity) * 100
                        capacity_utilizations.append(capacity_utilization)
                
                if capacity_utilizations:
                    avg_capacity_utilization = sum(capacity_utilizations) / len(capacity_utilizations)
            
            utilization_data.append({
                'timetable_id': str(timetable.timetable_id),
                'timetable_name': timetable.name,
                'school': timetable.school.name,
                'semester': timetable.semester,
                'academic_year': timetable.academic_year,
                'total_slots': total_slots,
                'total_venues': total_venues,
                'total_lecturers': total_lecturers,
                'slot_utilization': round(slot_utilization, 2),
                'capacity_utilization': round(avg_capacity_utilization, 2),
                'generated_at': timetable.generated_at
            })
        
        response = Response({
            'success': True,
            'total_timetables': len(utilization_data),
            'utilization_data': utilization_data
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response

class LecturerWorkloadReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        department_id = request.query_params.get('department_id')
        min_hours = request.query_params.get('min_hours', 0)
        max_hours = request.query_params.get('max_hours', 100)
        
        try:
            min_hours = int(min_hours)
            max_hours = int(max_hours)
        except ValueError:
            return Response({
                'success': False,
                'message': 'min_hours and max_hours must be numbers'
            }, status=400)
        
        # Get lecturers
        lecturers_query = Lecturer.objects.all()
        
        if department_id:
            try:
                department = Department.objects.get(department_id=department_id)
                lecturers_query = lecturers_query.filter(departments=department)
            except Department.DoesNotExist:
                pass
        
        workload_data = []
        
        for lecturer in lecturers_query:
            # Get current semester slots (simplified – use the first published timetable of the semester)
            # This could be improved, but for demo we'll use a simple approach
            current_semester = 1  # Default, should be based on current date
            timetables = Timetable.objects.filter(
                school=lecturer.primary_department().school if lecturer.primary_department() else None,
                semester=current_semester,
                status='published'
            )
            
            total_hours = 0
            for timetable in timetables:
                slots = TimetableSlot.objects.filter(
                    timetable=timetable,
                    lecturer=lecturer
                )
                total_hours += sum(slot.unit.weekly_hours for slot in slots)
            
            if min_hours <= total_hours <= max_hours:
                utilization = (total_hours / lecturer.max_weekly_hours) * 100 if lecturer.max_weekly_hours > 0 else 0
                
                primary_dept = lecturer.primary_department()
                dept_name = primary_dept.name if primary_dept else "—"
                
                workload_data.append({
                    'lecturer_id': str(lecturer.lecturer_id),
                    'lecturer_name': f"{lecturer.user.first_name} {lecturer.user.last_name}",
                    'department': dept_name,
                    'title': lecturer.title or 'N/A',
                    'total_hours': total_hours,
                    'max_hours': lecturer.max_weekly_hours,
                    'utilization': round(utilization, 2),
                    'status': 'Overloaded' if total_hours > lecturer.max_weekly_hours else 'Normal'
                })
        
        # Sort by utilization (highest first)
        workload_data.sort(key=lambda x: x['utilization'], reverse=True)
        
        # Calculate statistics
        total_lecturers = len(workload_data)
        overloaded = len([w for w in workload_data if w['status'] == 'Overloaded'])
        normal = len([w for w in workload_data if w['status'] == 'Normal'])
        
        avg_utilization = sum(w['utilization'] for w in workload_data) / total_lecturers if total_lecturers > 0 else 0
        
        response = Response({
            'success': True,
            'filters': {
                'department_id': department_id,
                'min_hours': min_hours,
                'max_hours': max_hours
            },
            'statistics': {
                'total_lecturers': total_lecturers,
                'overloaded': overloaded,
                'normal': normal,
                'avg_utilization': round(avg_utilization, 2)
            },
            'workload_data': workload_data
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response

class StudentAttendanceReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        # This is a placeholder - actual attendance tracking would need to be implemented
        # For now, we'll return sample data structure
        
        response = Response({
            'success': True,
            'message': 'Attendance tracking feature not implemented yet',
            'sample_structure': {
                'student_id': 'UUID',
                'student_name': 'Full Name',
                'registration_number': 'REG123',
                'course': 'Course Name',
                'total_classes': 0,
                'attended': 0,
                'attendance_rate': 0.0,
                'last_attended': 'Date'
            }
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response

class NotificationLogsView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def get(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        channel = request.query_params.get('channel')
        notification_type = request.query_params.get('type')
        
        logs_query = Notification.objects.all()
        
        if start_date:
            try:
                start_date_obj = datetime.fromisoformat(start_date)
                logs_query = logs_query.filter(created_at__gte=start_date_obj)
            except ValueError:
                pass
        
        if end_date:
            try:
                end_date_obj = datetime.fromisoformat(end_date)
                logs_query = logs_query.filter(created_at__lte=end_date_obj)
            except ValueError:
                pass
        
        if channel:
            logs_query = logs_query.filter(channel=channel)
        
        if notification_type:
            logs_query = logs_query.filter(notification_type=notification_type)
        
        total_notifications = logs_query.count()
        sent_notifications = logs_query.filter(sent_at__isnull=False).count()
        
        # Group by type
        by_type = logs_query.values('notification_type').annotate(count=Count('notification_id'))
        
        # Group by channel
        by_channel = logs_query.values('channel').annotate(count=Count('notification_id'))
        
        # Success rate
        success_rate = (sent_notifications / total_notifications * 100) if total_notifications > 0 else 0
        
        # Recent notifications
        recent_logs = logs_query.order_by('-created_at')[:50]
        recent_data = NotificationSerializer(recent_logs, many=True).data
        
        response = Response({
            'success': True,
            'period': {
                'start_date': start_date,
                'end_date': end_date
            },
            'summary': {
                'total_notifications': total_notifications,
                'sent_notifications': sent_notifications,
                'success_rate': round(success_rate, 2),
                'by_type': list(by_type),
                'by_channel': list(by_channel)
            },
            'recent_notifications': recent_data
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response

class SystemLogsView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    
    def get(self, request):
        log_type = request.query_params.get('log_type')
        user_id = request.query_params.get('user_id')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        logs_query = SystemLog.objects.all()
        
        if log_type:
            # Convert to uppercase to match model choices
            log_type_upper = log_type.upper()
            logs_query = logs_query.filter(log_type=log_type_upper)
        
        if user_id:
            try:
                user = CustomUser.objects.get(user_id=user_id)
                logs_query = logs_query.filter(user=user)
            except CustomUser.DoesNotExist:
                pass
        
        if start_date:
            try:
                start_date_obj = datetime.fromisoformat(start_date)
                logs_query = logs_query.filter(created_at__gte=start_date_obj)
            except ValueError:
                pass
        
        if end_date:
            try:
                end_date_obj = datetime.fromisoformat(end_date)
                logs_query = logs_query.filter(created_at__lte=end_date_obj)
            except ValueError:
                pass
        
        logs = logs_query.order_by('-created_at')[:100]  # Last 100 logs
        
        # Statistics by log type
        stats_by_type = SystemLog.objects.values('log_type').annotate(
            count=Count('log_id'),
            last_entry=Max('created_at')
        ).order_by('-count')
        
        response = Response({
            'success': True,
            'total_logs': logs_query.count(),
            'stats_by_type': list(stats_by_type),
            'recent_logs': SystemLogSerializer(logs, many=True).data
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response

class ExportPDFReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def post(self, request):
        report_type = request.data.get('report_type')
        parameters = request.data.get('parameters', {})
        
        # This is a placeholder - actual PDF generation would use reportlab
        # For now, return the data that would be used for PDF generation
        
        return Response({
            'success': True,
            'message': 'PDF export would be generated here',
            'report_type': report_type,
            'parameters': parameters,
            'download_url': f'/api/reports/export/pdf/{report_type}/'
        })

# ==================== REAL DATA REPORTS (replaces placeholders) ====================

class SummaryReportView(APIView):
    """
    Return overall summary counts.
    Endpoint: /api/reports/summary/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Real counts
        total_units = Unit.objects.count()
        total_lecturers = Lecturer.objects.count()
        total_students = Student.objects.count()
        total_venues = Venue.objects.count()

        # Calculate average occupancy: total booked slots / (total possible slots)
        # Use published timetables only
        published_timetables = Timetable.objects.filter(status='published')
        total_booked_slots = TimetableSlot.objects.filter(timetable__in=published_timetables).count()
        # Maximum possible slots per timetable: 14 weeks × 5 days × 6 time slots
        max_slots_per_timetable = 14 * 5 * 6
        total_possible_slots = published_timetables.count() * max_slots_per_timetable
        avg_occupancy = round((total_booked_slots / total_possible_slots * 100), 1) if total_possible_slots else 0

        data = {
            'total_units': total_units,
            'total_lecturers': total_lecturers,
            'total_students': total_students,
            'total_venues': total_venues,
            'avg_occupancy': avg_occupancy,
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class OccupancyReportView(APIView):
    """
    Return venue occupancy over time (by day of week).
    Endpoint: /api/reports/occupancy/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Get all published timetable slots
        slots = TimetableSlot.objects.filter(timetable__status='published')

        # Day order
        day_order = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        day_labels = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

        # Count slots per day
        day_counts = {day: 0 for day in day_order}
        for slot in slots:
            day_counts[slot.day] += 1

        # Total possible slots: number of venues × number of time slots per day (6) × number of weeks (14)
        total_venues = Venue.objects.filter(is_active=True).count()
        time_slots_per_day = 6
        weeks = 14
        max_slots_per_day = total_venues * time_slots_per_day * weeks

        # Calculate occupancy percentage
        values = []
        for day in day_order:
            if max_slots_per_day > 0:
                occ = round((day_counts[day] / max_slots_per_day) * 100, 1)
            else:
                occ = 0
            values.append(occ)

        response = Response({
            'labels': day_labels,
            'values': values
        })
        response['Cache-Control'] = 'private, max-age=60'
        return response


class WorkloadReportView(APIView):
    """
    Return lecturer workload distribution.
    Endpoint: /api/reports/workload/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Compute lecturer total weekly hours from published timetables
        # We'll use all timetables (current semester? could filter, but for simplicity use all published)
        lecturers = Lecturer.objects.all()
        underloaded = 0
        normal = 0
        overloaded = 0

        # For each lecturer, sum weekly hours from all published timetables
        for lecturer in lecturers:
            total_hours = 0
            slots = TimetableSlot.objects.filter(
                lecturer=lecturer,
                timetable__status='published'
            ).select_related('unit')
            for slot in slots:
                total_hours += slot.unit.weekly_hours
            max_hours = lecturer.max_weekly_hours
            if max_hours and total_hours > max_hours:
                overloaded += 1
            elif total_hours < 15:  # Arbitrary threshold, can be adjusted
                underloaded += 1
            else:
                normal += 1

        data = {
            'labels': ['Underloaded (<15h)', 'Normal (15-25h)', 'Overloaded (>25h)'],
            'values': [underloaded, normal, overloaded]
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class UnitTypeReportView(APIView):
    """
    Return breakdown of unit types.
    Endpoint: /api/reports/unit-types/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Count units by unit_type
        types = Unit.objects.values('unit_type').annotate(count=Count('id'))
        labels = [t['unit_type'].capitalize() for t in types]
        values = [t['count'] for t in types]
        data = {'labels': labels, 'values': values}
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class TopVenuesReportView(APIView):
    """
    Return most utilized venues.
    Endpoint: /api/reports/top-venues/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Get all published timetable slots
        slots = TimetableSlot.objects.filter(timetable__status='published').select_related('venue')

        # Count slots per venue
        venue_counts = {}
        for slot in slots:
            if slot.venue:
                venue_counts[slot.venue] = venue_counts.get(slot.venue, 0) + 1

        # Compute utilization percentage: (booked slots / total possible slots) * 100
        # Total possible slots per venue: 14 weeks × 5 days × 6 time slots = 420
        total_possible_slots = 14 * 5 * 6
        venues_data = []
        for venue, count in venue_counts.items():
            utilization = round((count / total_possible_slots) * 100, 1) if total_possible_slots > 0 else 0
            venues_data.append({
                'name': venue.name,
                'type': venue.venue_type,
                'capacity': venue.capacity,
                'bookings': count,
                'utilization': utilization,
                'trend': 0  # placeholder; could be computed from previous period
            })

        # Sort by utilization descending and take top 5
        venues_data.sort(key=lambda x: x['utilization'], reverse=True)
        top_venues = venues_data[:5]

        response = Response(top_venues)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class ScheduleConflictReportView(APIView):
    """
    Returns schedule conflicts by day (for the new reports dashboard).
    Endpoint: /api/reports/conflicts/
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Detect conflicts: double-booked slots for same venue at same time
        # We'll consider all published timetables
        slots = TimetableSlot.objects.filter(timetable__status='published').select_related('venue')

        # Group by (venue_id, day, time_slot, week_number)
        group_key = {}
        conflicts_per_day = {day: 0 for day in ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']}
        for slot in slots:
            if not slot.venue:
                continue
            key = (slot.venue_id, slot.day, slot.time_slot, slot.week_number)
            group_key.setdefault(key, []).append(slot)

        for key, slot_list in group_key.items():
            if len(slot_list) > 1:
                day = key[1]
                if day in conflicts_per_day:
                    conflicts_per_day[day] += 1

        day_order = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
        labels = [d.capitalize() for d in day_order]
        values = [conflicts_per_day[day] for day in day_order]

        data = {
            'labels': labels,
            'values': values
        }
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response


class ExportExcelReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminOrHOD]
    
    def post(self, request):
        report_type = request.data.get('report_type')
        parameters = request.data.get('parameters', {})
        
        # This is a placeholder - actual Excel generation would use openpyxl
        return Response({
            'success': True,
            'message': 'Excel export would be generated here',
            'report_type': report_type,
            'parameters': parameters,
            'download_url': f'/api/reports/export/excel/{report_type}/'
        })