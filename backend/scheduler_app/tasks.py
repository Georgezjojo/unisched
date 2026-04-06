# backend/scheduler_app/tasks.py

from celery import shared_task, current_app
from celery.utils.log import get_task_logger
from datetime import datetime, timedelta
import time
import sys
import pytz
import os
from pathlib import Path
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Q, Count, Sum
from django.utils import timezone
import requests
import json
import traceback

# Add the project root to Python path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from .models import (
    CustomUser, School, Department, Course, Unit, Lecturer,
    Student, Venue, Timetable, TimetableSlot, Notification,
    NotificationPreference, SystemLog, StudentUnit, LecturerUnit,
    SchoolEvent
)
from .ai_scheduler.genetic_algorithm import GeneticAlgorithmScheduler
from .ai_scheduler.constraint_solver import ConstraintSolver
from .ai_scheduler.notification_engine import NotificationEngine
from .ai_scheduler.exam_scheduler import generate_exam_timetable
from .models import Exam

logger = get_task_logger(__name__)


# ========== NOTIFICATION HELPERS ==========
def send_timetable_published_notifications(timetable):
    """
    Send in-app notifications and emails to all affected users when a timetable is published.
    Affected users: lecturers who have slots, HODs of departments involved, school dean, university timetabler.
    """
    slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'lecturer__user')
    if not slots.exists():
        return

    # 1. Notify lecturers
    lecturer_ids = slots.values_list('lecturer_id', flat=True).distinct()
    lecturers = Lecturer.objects.filter(lecturer_id__in=lecturer_ids).select_related('user')
    for lecturer in lecturers:
        if lecturer.user:
            Notification.objects.create(
                user=lecturer.user,
                notification_type='timetable_update',
                channel='all',
                title='New Timetable Published',
                message=f'A new timetable "{timetable.name}" has been published for your department. Please check your schedule.',
                data={'timetable_id': str(timetable.timetable_id)},
                scheduled_for=timezone.now()
            )
            if lecturer.user.email:
                send_mail(
                    f'New Timetable Published: {timetable.name}',
                    f'Dear {lecturer.user.get_full_name()},\n\nA new timetable "{timetable.name}" has been published for your department. Please log in to view your updated schedule.\n\nBest regards,\nUniversity Timetable System',
                    settings.DEFAULT_FROM_EMAIL,
                    [lecturer.user.email],
                    fail_silently=True,
                )

    # 2. Notify HODs of departments that have units in this timetable
    unit_pks = slots.values_list('unit_id', flat=True).distinct()  # primary keys of Unit
    departments = Department.objects.filter(
        courses__units__pk__in=unit_pks   # FIXED: use pk instead of unit_id (UUID)
    ).distinct().select_related('hod')
    for dept in departments:
        if dept.hod:
            Notification.objects.create(
                user=dept.hod,
                notification_type='timetable_update',
                channel='all',
                title='New Timetable Published',
                message=f'A new timetable "{timetable.name}" has been published for your department ({dept.name}). Please review it.',
                data={'timetable_id': str(timetable.timetable_id)},
                scheduled_for=timezone.now()
            )
            if dept.hod.email:
                send_mail(
                    f'New Timetable Published: {timetable.name}',
                    f'Dear HOD {dept.hod.get_full_name()},\n\nA new timetable "{timetable.name}" has been published for your department ({dept.name}). Please log in to review it.\n\nBest regards,\nUniversity Timetable System',
                    settings.DEFAULT_FROM_EMAIL,
                    [dept.hod.email],
                    fail_silently=True,
                )

    # 3. Notify dean of the school
    school = timetable.school
    if school.dean and school.dean.email:
        Notification.objects.create(
            user=school.dean,
            notification_type='timetable_update',
            channel='all',
            title='New Timetable Published',
            message=f'A new timetable "{timetable.name}" has been published for your school ({school.name}). Please review it.',
            data={'timetable_id': str(timetable.timetable_id)},
            scheduled_for=timezone.now()
        )
        send_mail(
            f'New Timetable Published: {timetable.name}',
            f'Dear Dean {school.dean.get_full_name()},\n\nA new timetable "{timetable.name}" has been published for your school ({school.name}). Please log in to review it.\n\nBest regards,\nUniversity Timetable System',
            settings.DEFAULT_FROM_EMAIL,
            [school.dean.email],
            fail_silently=True,
        )

    # 4. Notify university timetabler (if exists)
    uni_timetablers = CustomUser.objects.filter(role='university_timetabler', is_active=True)
    for user in uni_timetablers:
        Notification.objects.create(
            user=user,
            notification_type='timetable_update',
            channel='all',
            title='New Timetable Published',
            message=f'A new timetable "{timetable.name}" has been published for {school.name}. Please review it.',
            data={'timetable_id': str(timetable.timetable_id)},
            scheduled_for=timezone.now()
        )
        if user.email:
            send_mail(
                f'New Timetable Published: {timetable.name}',
                f'Dear University Timetabler,\n\nA new timetable "{timetable.name}" has been published for {school.name}. Please log in to review it.\n\nBest regards,\nUniversity Timetable System',
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )

    SystemLog.objects.create(
        log_type='NOTIFICATION_SENT',
        user=None,
        action=f'Timetable published notifications sent for {timetable.name}',
        details={
            'timetable_id': str(timetable.timetable_id),
            'lecturers_notified': lecturer_ids.count(),
            'hods_notified': departments.count(),
            'dean_notified': bool(school.dean),
            'timestamp': timezone.now().isoformat()
        }
    )


def send_exam_generated_notifications(exam_ids, scope_info):
    """
    Send notifications when exams are generated.
    exam_ids: list of Exam primary keys
    scope_info: dict with scope_type, school_name, department_name, etc.
    """
    exams = Exam.objects.filter(exam_id__in=exam_ids).select_related('unit', 'venue')
    if not exams.exists():
        return

    unit_pks = exams.values_list('unit_id', flat=True).distinct()  # primary keys of Unit
    lecturer_ids = LecturerUnit.objects.filter(unit__pk__in=unit_pks).values_list('lecturer_id', flat=True).distinct()
    lecturers = Lecturer.objects.filter(lecturer_id__in=lecturer_ids).select_related('user')
    for lecturer in lecturers:
        if lecturer.user:
            Notification.objects.create(
                user=lecturer.user,
                notification_type='exam_reminder',
                channel='all',
                title='New Exam Schedule Generated',
                message=f'Exam schedule has been generated for your units. Please check the exam timetable.',
                data={'scope': scope_info},
                scheduled_for=timezone.now()
            )
            if lecturer.user.email:
                send_mail(
                    'New Exam Schedule Generated',
                    f'Dear {lecturer.user.get_full_name()},\n\nAn exam schedule has been generated. Please log in to view your exam timetable.\n\nBest regards,\nUniversity Timetable System',
                    settings.DEFAULT_FROM_EMAIL,
                    [lecturer.user.email],
                    fail_silently=True,
                )

    departments = Department.objects.filter(
        courses__units__pk__in=unit_pks   # FIXED: use pk instead of unit_id (UUID)
    ).distinct().select_related('hod')
    for dept in departments:
        if dept.hod:
            Notification.objects.create(
                user=dept.hod,
                notification_type='exam_reminder',
                channel='all',
                title='New Exam Schedule Generated',
                message=f'Exam schedule has been generated for your department ({dept.name}). Please review it.',
                data={'scope': scope_info},
                scheduled_for=timezone.now()
            )
            if dept.hod.email:
                send_mail(
                    'New Exam Schedule Generated',
                    f'Dear HOD {dept.hod.get_full_name()},\n\nAn exam schedule has been generated for your department ({dept.name}). Please log in to review it.\n\nBest regards,\nUniversity Timetable System',
                    settings.DEFAULT_FROM_EMAIL,
                    [dept.hod.email],
                    fail_silently=True,
                )

    if scope_info.get('school_name'):
        school = School.objects.filter(name=scope_info['school_name']).first()
        if school and school.dean and school.dean.email:
            Notification.objects.create(
                user=school.dean,
                notification_type='exam_reminder',
                channel='all',
                title='New Exam Schedule Generated',
                message=f'Exam schedule has been generated for your school ({school.name}). Please review it.',
                data={'scope': scope_info},
                scheduled_for=timezone.now()
            )
            send_mail(
                'New Exam Schedule Generated',
                f'Dear Dean {school.dean.get_full_name()},\n\nAn exam schedule has been generated for your school ({school.name}). Please log in to review it.\n\nBest regards,\nUniversity Timetable System',
                settings.DEFAULT_FROM_EMAIL,
                [school.dean.email],
                fail_silently=True,
            )

    uni_timetablers = CustomUser.objects.filter(role='university_timetabler', is_active=True)
    for user in uni_timetablers:
        Notification.objects.create(
            user=user,
            notification_type='exam_reminder',
            channel='all',
            title='New Exam Schedule Generated',
            message=f'Exam schedule has been generated for {scope_info.get("scope_type", "a scope")}. Please review it.',
            data={'scope': scope_info},
            scheduled_for=timezone.now()
        )
        if user.email:
            send_mail(
                'New Exam Schedule Generated',
                f'Dear University Timetabler,\n\nAn exam schedule has been generated. Please log in to review it.\n\nBest regards,\nUniversity Timetable System',
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )


# ========== EXAM GENERATION TASK ==========
@shared_task(bind=True, max_retries=3)
def generate_exam_timetable_task(self, payload):
    """
    Celery task to generate an exam timetable using the AI scheduler.
    payload: dict containing all necessary parameters.
    """
    try:
        scope_type = payload.get('scope_type')
        school_id = payload.get('school_id')
        department_id = payload.get('department_id')
        semester = payload.get('semester')
        academic_year = payload.get('academic_year')
        start_date = payload.get('start_date')
        end_date = payload.get('end_date')
        exam_type = payload.get('exam_type')
        algorithm = payload.get('algorithm', 'genetic')
        consider_existing = payload.get('consider_existing', False)

        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

        if exam_type == 'cat':
            exam_type = 'cat1'
        elif exam_type == 'exam':
            exam_type = 'final'

        scheduled_exams = generate_exam_timetable(
            scope_type=scope_type,
            school_id=school_id,
            department_id=department_id,
            semester=semester,
            academic_year=academic_year,
            start_date=start_date,
            end_date=end_date,
            exam_type=exam_type,
            algorithm=algorithm
        )

        created_ids = []
        for ex in scheduled_exams:
            exam_obj = Exam.objects.create(
                unit=ex['unit'],
                exam_type=ex['exam_type'],
                date=ex['date'],
                start_time=ex['start_time'],
                end_time=ex['end_time'],
                venue=ex['venue'],
                duration_minutes=ex['duration_minutes'],
                seat_number=ex.get('seat_number', None)
            )
            created_ids.append(str(exam_obj.exam_id))

        if created_ids:
            scope_info = {
                'scope_type': scope_type,
                'school_id': school_id,
                'department_id': department_id,
                'semester': semester,
                'academic_year': academic_year,
            }
            if scope_type == 'school' and school_id:
                try:
                    school = School.objects.get(school_id=school_id)
                    scope_info['school_name'] = school.name
                except School.DoesNotExist:
                    pass
            elif scope_type == 'department' and department_id:
                try:
                    dept = Department.objects.get(department_id=department_id)
                    scope_info['department_name'] = dept.name
                    if dept.school:
                        scope_info['school_name'] = dept.school.name
                except Department.DoesNotExist:
                    pass
            send_exam_generated_notifications(created_ids, scope_info)

        return {'success': True, 'created': created_ids, 'count': len(created_ids)}

    except Exception as e:
        self.retry(exc=e, countdown=60)


def get_default_availability():
    """Helper function to get default availability matrix."""
    days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
    time_slots = ['07:00-09:00', '09:00-11:00', '11:00-13:00',
                  '13:00-15:00', '15:00-17:00', '17:00-19:00']
    availability = {}
    for day in days:
        availability[day] = {slot: True for slot in time_slots}
    return availability


def _generate_for_school(task_args):
    """
    Helper that contains the original single-school generation logic.
    Returns a dict with 'success', 'timetable_id', etc.
    Now respects scope_type (school, department, course) for filtering.
    """
    user = None
    department = None
    course = None
    try:
        user = CustomUser.objects.get(pk=task_args.get('user_id'))
        school = School.objects.get(pk=task_args.get('school_id'))
        semester = task_args.get('semester')
        academic_year = task_args.get('academic_year')
        validated = task_args.get('validated_data', {})
        scope_type = task_args.get('scope_type')
        scope_id = task_args.get('scope_id')

        # ===== DETERMINE UNITS BASED ON SCOPE =====
        if scope_type == 'school':
            departments = Department.objects.filter(school=school)
            courses = Course.objects.filter(department__in=departments)
            units = Unit.objects.filter(
                course__in=courses,
                semester=semester
            ).select_related('course')
        elif scope_type == 'department':
            units = Unit.objects.filter(
                course__department_id=scope_id,
                semester=semester
            ).select_related('course')
            try:
                department = Department.objects.get(pk=scope_id)
            except Department.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Department {scope_id} not found',
                    'message': 'Timetable generation failed: department not found'
                }
        elif scope_type == 'course':
            units = Unit.objects.filter(
                course_id=scope_id,
                semester=semester
            ).select_related('course')
            try:
                course = Course.objects.get(pk=scope_id)
            except Course.DoesNotExist:
                return {
                    'success': False,
                    'error': f'Course {scope_id} not found',
                    'message': 'Timetable generation failed: course not found'
                }
        else:
            departments = Department.objects.filter(school=school)
            courses = Course.objects.filter(department__in=departments)
            units = Unit.objects.filter(
                course__in=courses,
                semester=semester
            ).select_related('course')

        if not units.exists():
            return {
                'success': False,
                'error': 'No units found for the selected criteria',
                'message': 'Timetable generation failed: No units to schedule'
            }

        # ===== DETERMINE LECTURERS BASED ON SCOPE =====
        if scope_type == 'school':
            lecturers = Lecturer.objects.filter(
                department_assignments__department__in=departments
            ).distinct().select_related('user')
        elif scope_type == 'department':
            lecturers = Lecturer.objects.filter(
                department_assignments__department_id=scope_id
            ).distinct().select_related('user')
        elif scope_type == 'course':
            course_units = Unit.objects.filter(course_id=scope_id).values_list('unit_id', flat=True)
            lecturers = Lecturer.objects.filter(
                teachable_units__unit_id__in=course_units
            ).distinct().select_related('user')
        else:
            departments = Department.objects.filter(school=school)
            lecturers = Lecturer.objects.filter(
                department_assignments__department__in=departments
            ).distinct().select_related('user')

        # ===== DETERMINE VENUES =====
        venues = Venue.objects.filter(
            Q(school=school) | Q(is_shared=True),
            is_active=True
        )

        if not venues.exists():
            return {
                'success': False,
                'error': 'No venues available',
                'message': 'Timetable generation failed: No venues found'
            }

        # Prepare data for AI
        units_data = []
        units_with_lecturers = 0
        for unit in units:
            expected_students = StudentUnit.objects.filter(unit=unit).count()
            unit_dict = {
                'unit_id': str(unit.pk),
                'code': unit.code,
                'name': unit.name,
                'weekly_hours': unit.weekly_hours or 3,
                'credit_hours': unit.credit_hours or 3,
                'expected_students': expected_students or 30,
                'year_of_study': unit.year_of_study or 1,
                'requires_lab': getattr(unit, 'requires_lab', False)
            }
            if LecturerUnit.objects.filter(unit=unit).exists():
                units_with_lecturers += 1
            units_data.append(unit_dict)

        if units_with_lecturers == 0:
            return {
                'success': False,
                'error': 'No lecturers assigned to any unit',
                'message': 'No lecturers are assigned to teach any units in this scope. Please assign lecturers to units first.'
            }

        logger.info(f"Total units: {len(units_data)}, units with at least one lecturer: {units_with_lecturers}")

        lecturers_data = []
        for lecturer in lecturers:
            teachable_units = LecturerUnit.objects.filter(
                lecturer=lecturer
            ).values_list('unit__pk', flat=True)

            current_hours = 0
            slots = TimetableSlot.objects.filter(
                lecturer=lecturer,
                timetable__semester=semester,
                timetable__academic_year=academic_year
            ).select_related('unit')
            for slot in slots:
                current_hours += slot.unit.weekly_hours

            lecturers_data.append({
                'lecturer_id': str(lecturer.pk),
                'name': f"{lecturer.user.first_name} {lecturer.user.last_name}".strip(),
                'teachable_units': [str(uid) for uid in teachable_units],
                'max_weekly_hours': lecturer.max_weekly_hours or 20,
                'availability_matrix': lecturer.availability_matrix or get_default_availability(),
                'current_weekly_hours': current_hours
            })

        venues_data = []
        for venue in venues:
            venues_data.append({
                'venue_id': str(venue.pk),
                'name': venue.name,
                'capacity': venue.capacity,
                'venue_type': venue.venue_type,
                'has_projector': getattr(venue, 'has_projector', True),
                'has_computers': getattr(venue, 'has_computers', False)
            })

        # Filter units without lecturers
        unit_ids_with_lecturer = set()
        for lec in lecturers_data:
            unit_ids_with_lecturer.update(lec['teachable_units'])
        units_without_lecturer = [u for u in units_data if u['unit_id'] not in unit_ids_with_lecturer]
        if units_without_lecturer:
            logger.warning(f"Units without any assigned lecturer: {[u['code'] for u in units_without_lecturer]}")
            units_data = [u for u in units_data if u['unit_id'] in unit_ids_with_lecturer]

        if not units_data:
            return {
                'success': False,
                'error': 'No units with assigned lecturers',
                'message': 'No units have lecturers assigned. Please assign lecturers to units.'
            }

        logger.info(f"Starting GA with {len(units_data)} units, {len(lecturers_data)} lecturers, {len(venues_data)} venues")

        pop_size = validated.get('algorithm_params', {}).get('population_size', 100)
        generations = validated.get('algorithm_params', {}).get('generations', 200)
        mutation_rate = validated.get('algorithm_params', {}).get('mutation_rate', 0.1)
        crossover_rate = validated.get('algorithm_params', {}).get('crossover_rate', 0.8)

        scheduler = GeneticAlgorithmScheduler(
            population_size=pop_size,
            generations=generations,
            mutation_rate=mutation_rate,
            crossover_rate=crossover_rate
        )

        constraints = {
            'units': units_data,
            'lecturers': lecturers_data,
            'venues': venues_data,
            'hard_constraints': validated.get('hard_constraints', {}),
            'soft_constraints': validated.get('soft_constraints', {})
        }

        best_timetable, fitness_score = scheduler.run(
            units_data, lecturers_data, venues_data, constraints
        )

        if not best_timetable:
            return {
                'success': False,
                'error': 'No feasible timetable could be generated',
                'message': 'The AI could not find a valid schedule. Please check that there are enough lecturers, venues, and time slots.'
            }

        constraint_solver = ConstraintSolver()
        valid_slots, conflicts = constraint_solver.apply_constraints(
            best_timetable, constraints
        )

        # Create a meaningful name based on scope
        if scope_type == 'school':
            scope_name = school.name
        elif scope_type == 'department':
            scope_name = department.name
        elif scope_type == 'course':
            scope_name = course.name
        else:
            scope_name = school.name

        timetable = Timetable.objects.create(
            name=f"{scope_name} - Semester {semester} {academic_year}",
            semester=semester,
            academic_year=str(academic_year),
            school=school,
            status='published',
            published_at=timezone.now(),
            generated_by=user,
            ai_model_version='GA_v2.0',
            constraints_applied={
                'fitness_score': float(fitness_score),
                'conflicts_resolved': len([c for c in conflicts if c.get('resolved', False)]),
                'total_conflicts': len(conflicts),
                'total_slots': len(valid_slots),
                'units_scheduled': len(set(s['unit_id'] for s in valid_slots)),
                'lecturers_utilized': len(set(s['lecturer_id'] for s in valid_slots)),
                'venues_utilized': len(set(s['venue_id'] for s in valid_slots))
            }
        )

        slots_created = 0
        for slot_data in valid_slots:
            try:
                unit = Unit.objects.get(pk=slot_data['unit_id'])
                lecturer = Lecturer.objects.get(pk=slot_data['lecturer_id'])
                venue = Venue.objects.get(pk=slot_data['venue_id'])

                TimetableSlot.objects.create(
                    timetable=timetable,
                    unit=unit,
                    lecturer=lecturer,
                    venue=venue,
                    day=slot_data.get('day', 'monday'),
                    time_slot=slot_data.get('time_slot', '09:00-11:00'),
                    week_number=slot_data.get('week', 1),
                    topic=slot_data.get('topic', ''),
                    is_cat=slot_data.get('is_cat', False),
                    cat_type=slot_data.get('cat_type', None),
                    is_exam=slot_data.get('is_exam', False)
                )
                slots_created += 1
            except (Unit.DoesNotExist, Lecturer.DoesNotExist, Venue.DoesNotExist) as e:
                logger.warning(f"Failed to create slot: {e}")
                continue

        SystemLog.objects.create(
            log_type='TIMETABLE_GENERATION',
            user=user,
            action='Generated and published timetable',
            details={
                'timetable_id': str(timetable.timetable_id),
                'school': school.name,
                'scope_type': scope_type,
                'scope_id': scope_id,
                'semester': semester,
                'fitness_score': float(fitness_score),
                'slots_created': slots_created,
                'conflicts_resolved': len([c for c in conflicts if c.get('resolved', False)]),
                'timestamp': timezone.now().isoformat()
            }
        )

        send_timetable_published_notifications(timetable)

        return {
            'success': True,
            'timetable_id': str(timetable.timetable_id),
            'fitness_score': float(fitness_score),
            'total_slots': slots_created,
            'conflicts_resolved': len([c for c in conflicts if c.get('resolved', False)]),
            'message': 'Timetable generated and published successfully'
        }

    except CustomUser.DoesNotExist:
        error_msg = f"User with ID {task_args.get('user_id')} not found"
        logger.error(error_msg)
        return {'success': False, 'error': error_msg, 'message': 'User not found'}

    except School.DoesNotExist:
        error_msg = f"School with ID {task_args.get('school_id')} not found"
        logger.error(error_msg)
        return {'success': False, 'error': error_msg, 'message': 'School not found'}

    except Exception as e:
        error_msg = f"Timetable generation failed: {str(e)}"
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        if user:
            SystemLog.objects.create(
                log_type='SYSTEM_ERROR',
                user=user,
                action='Timetable generation failed',
                details={
                    'error': str(e),
                    'traceback': traceback.format_exc(),
                    'timestamp': timezone.now().isoformat()
                }
            )
        raise e


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_timetable_task(self, task_args):
    """
    Background task to generate timetable using AI algorithms.
    task_args is a dict containing:
        - scope_type: 'university', 'school', 'department', or 'course'
        - scope_id: ID of the selected scope (None for university)
        - school_id: ID of the school (for context, may be None for university)
        - semester: integer
        - academic_year: string like "2025/2026"
        - user_id: integer primary key of the user who triggered generation
        - validated_data: the full validated data (for constraints)
    """
    user = None
    try:
        user = CustomUser.objects.get(pk=task_args.get('user_id'))
        scope_type = task_args.get('scope_type')
        scope_id = task_args.get('scope_id')
        semester = task_args.get('semester')
        academic_year = task_args.get('academic_year')
        validated = task_args.get('validated_data', {})
        school_id = task_args.get('school_id')

        if scope_type == 'university':
            schools = School.objects.all()
            if not schools.exists():
                return {
                    'success': False,
                    'error': 'No schools found',
                    'message': 'Cannot generate university-wide timetable: no schools exist.'
                }

            results = []
            total_success = 0
            total_failure = 0
            for idx, school in enumerate(schools):
                existing = Timetable.objects.filter(
                    school=school,
                    semester=semester,
                    academic_year=academic_year
                ).exists()
                if existing:
                    results.append({
                        'school': school.name,
                        'success': False,
                        'message': 'Timetable already exists, skipping.'
                    })
                    total_failure += 1
                    continue

                progress = int((idx + 1) / len(schools) * 100)
                self.update_state(
                    state='PROGRESS',
                    meta={
                        'status': f'Generating timetable for {school.name} ({idx+1}/{len(schools)})',
                        'progress': progress,
                        'school': school.name
                    }
                )

                school_task_args = task_args.copy()
                school_task_args['scope_type'] = 'school'
                school_task_args['scope_id'] = school.pk
                school_task_args['school_id'] = school.pk
                school_task_args['validated_data'] = validated

                result = _generate_for_school(school_task_args)
                result['school'] = school.name
                results.append(result)
                if result.get('success'):
                    total_success += 1
                else:
                    total_failure += 1

            self.update_state(
                state='PROGRESS',
                meta={'status': 'Complete', 'progress': 100}
            )

            return {
                'success': True if total_success > 0 else False,
                'schools_generated': total_success,
                'schools_failed': total_failure,
                'results': results,
                'message': f'Generated and published {total_success} timetables across the university.'
            }

        else:
            result = _generate_for_school(task_args)
            return result

    except CustomUser.DoesNotExist:
        error_msg = f"User with ID {task_args.get('user_id')} not found"
        logger.error(error_msg)
        return {'success': False, 'error': error_msg, 'message': 'User not found'}
    except Exception as e:
        error_msg = f"Timetable generation failed: {str(e)}"
        logger.error(error_msg)
        logger.error(traceback.format_exc())
        if user:
            SystemLog.objects.create(
                log_type='SYSTEM_ERROR',
                user=user,
                action='Timetable generation failed',
                details={
                    'error': str(e),
                    'traceback': traceback.format_exc(),
                    'timestamp': timezone.now().isoformat()
                }
            )
        self.retry(exc=e, countdown=60)
        return {'success': False, 'error': str(e), 'message': 'Timetable generation failed'}


# ========== OTHER TASKS ==========
@shared_task
def send_timetable_published_emails(timetable_id):
    """
    Send email notifications to all students and lecturers affected by a published timetable.
    """
    try:
        timetable = Timetable.objects.get(timetable_id=timetable_id)
        slots = TimetableSlot.objects.filter(timetable=timetable)
        unit_ids = slots.values_list('unit_id', flat=True).distinct()
        units = Unit.objects.filter(unit_id__in=unit_ids)

        student_emails = set()
        for unit in units:
            student_units = StudentUnit.objects.filter(unit=unit).select_related('student__user')
            for student_unit in student_units:
                if student_unit.student.user.email:
                    student_emails.add(student_unit.student.user.email)

        lecturer_emails = set()
        for slot in slots:
            if slot.lecturer.user.email:
                lecturer_emails.add(slot.lecturer.user.email)

        subject = f"New Timetable Published: {timetable.name}"
        message = f"""
Dear Student/Lecturer,

A new timetable has been published for {timetable.name} ({timetable.academic_year}, Semester {timetable.semester}).

Please log in to the system to view your updated schedule.

Best regards,
University Timetable System
        """

        if student_emails:
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                list(student_emails),
                fail_silently=True,
            )
        if lecturer_emails:
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                list(lecturer_emails),
                fail_silently=True,
            )

        logger.info(f"Sent timetable published emails for {timetable.name} to {len(student_emails)} students and {len(lecturer_emails)} lecturers")

        return {
            'success': True,
            'students_notified': len(student_emails),
            'lecturers_notified': len(lecturer_emails),
            'timetable_id': str(timetable_id)
        }

    except Timetable.DoesNotExist:
        logger.error(f"Timetable {timetable_id} not found")
        return {'success': False, 'error': 'Timetable not found'}
    except Exception as e:
        logger.error(f"Failed to send timetable published emails: {e}")
        return {'success': False, 'error': str(e)}


@shared_task
def send_scheduled_notifications():
    now = timezone.now()
    five_minutes_ago = now - timedelta(minutes=5)

    notifications = Notification.objects.filter(
        scheduled_for__lte=now,
        scheduled_for__gte=five_minutes_ago,
        sent_at__isnull=True,
        is_active=True
    ).select_related('user')

    notification_engine = NotificationEngine()
    sent_count = 0
    failed_count = 0
    skipped_count = 0

    for notification in notifications:
        try:
            prefs, _ = NotificationPreference.objects.get_or_create(
                user=notification.user,
                defaults={
                    'email_notifications': True,
                    'sms_notifications': False,
                    'push_notifications': True,
                    'morning_reminder': True,
                    'pre_class_reminder': True,
                    'venue_change_alerts': True,
                    'timetable_update_alerts': True
                }
            )

            should_send = True
            if notification.notification_type == 'class_reminder':
                if notification.channel == 'sms' and not prefs.sms_notifications:
                    should_send = False
                elif notification.channel == 'email' and not prefs.email_notifications:
                    should_send = False
                elif notification.channel == 'push' and not prefs.push_notifications:
                    should_send = False
                if not prefs.pre_class_reminder:
                    should_send = False
            elif notification.notification_type == 'venue_change':
                if not prefs.venue_change_alerts:
                    should_send = False
            elif notification.notification_type == 'timetable_update':
                if not prefs.timetable_update_alerts:
                    should_send = False
            elif notification.notification_type == 'morning_reminder':
                if not prefs.morning_reminder:
                    should_send = False

            if not should_send:
                notification.sent_at = now
                notification.save()
                skipped_count += 1
                continue

            success = False

            if notification.channel in ['sms', 'all'] and notification.user.phone_number:
                try:
                    sms_success, _ = notification_engine.send_sms(
                        notification.user.phone_number,
                        notification.message
                    )
                    if sms_success:
                        notification.sent_via_sms = True
                        success = True
                except Exception as e:
                    logger.error(f"SMS failed for {notification.user.email}: {e}")

            if notification.channel in ['email', 'all'] and notification.user.email:
                try:
                    html_content = None
                    if notification.data and notification.data.get('html'):
                        html_content = notification.data['html']

                    if html_content:
                        email_success, _ = notification_engine.send_email(
                            notification.user.email,
                            notification.title,
                            notification.message,
                            html_content
                        )
                    else:
                        email_success, _ = notification_engine.send_email(
                            notification.user.email,
                            notification.title,
                            notification.message
                        )
                    if email_success:
                        notification.sent_via_email = True
                        success = True
                except Exception as e:
                    logger.error(f"Email failed for {notification.user.email}: {e}")

            if notification.channel in ['push', 'all']:
                success = True

            if success:
                notification.sent_at = now
                notification.save()
                sent_count += 1
                SystemLog.objects.create(
                    log_type='NOTIFICATION_SENT',
                    user=notification.user,
                    action=f'Sent {notification.notification_type}',
                    details={
                        'notification_id': str(notification.pk),
                        'channel': notification.channel,
                        'type': notification.notification_type,
                        'timestamp': now.isoformat()
                    }
                )
            else:
                failed_count += 1
        except Exception as e:
            logger.error(f"Notification processing failed for ID {notification.pk}: {e}")
            failed_count += 1

    return {
        'sent': sent_count,
        'failed': failed_count,
        'skipped': skipped_count,
        'total': notifications.count(),
        'timestamp': now.isoformat()
    }


@shared_task
def send_morning_reminders():
    local_tz = pytz.timezone(settings.TIME_ZONE)
    now_local = timezone.now().astimezone(local_tz)
    tomorrow_local = now_local + timedelta(days=1)
    tomorrow_day = tomorrow_local.strftime('%A').lower()
    current_week = tomorrow_local.isocalendar()[1]

    notification_engine = NotificationEngine()
    tomorrow_slots = TimetableSlot.objects.filter(
        day=tomorrow_day,
        week_number=current_week
    ).select_related('unit', 'lecturer', 'venue', 'timetable')

    notifications_created = 0
    scheduled_time = timezone.now() + timedelta(days=1)
    # Adjust scheduled_time to 6 AM local time next day
    scheduled_time_local = scheduled_time.astimezone(local_tz).replace(hour=6, minute=0, second=0, microsecond=0)
    scheduled_time_utc = scheduled_time_local.astimezone(pytz.UTC)

    for slot in tomorrow_slots:
        # Notify students (same as before but using scheduled_time_utc)
        student_units = StudentUnit.objects.filter(unit=slot.unit).select_related('student__user')
        for su in student_units:
            student = su.student
            if not student or not student.user:
                continue
            prefs, _ = NotificationPreference.objects.get_or_create(
                user=student.user,
                defaults={'email_notifications': True, 'morning_reminder': True}
            )
            if prefs.morning_reminder:
                class_info = {
                    'unit_name': slot.unit.name,
                    'unit_code': slot.unit.code,
                    'lecturer_name': f"{slot.lecturer.user.first_name} {slot.lecturer.user.last_name}".strip(),
                    'venue_name': slot.venue.name,
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'week': slot.week_number,
                    'topic': slot.topic or 'To be announced',
                }
                msg_data = notification_engine.generate_class_reminder(class_info, 'student')
                Notification.objects.create(
                    user=student.user,
                    notification_type='morning_reminder',
                    channel='email' if prefs.email_notifications else 'push',
                    title=msg_data['subject'],
                    message=msg_data['plain'],
                    data={
                        'html': msg_data.get('html'),
                        'sms': msg_data.get('sms'),
                        'slot_id': str(slot.pk),
                        'unit_id': str(slot.unit.pk),
                        'unit_code': slot.unit.code,
                        'class_time': f"{slot.day} {slot.time_slot}",
                        'venue': slot.venue.name
                    },
                    scheduled_for=scheduled_time_utc
                )
                notifications_created += 1

        # Notify lecturer similarly (keep existing logic but use scheduled_time_utc)
        lecturer = slot.lecturer
        if lecturer and lecturer.user:
            prefs, _ = NotificationPreference.objects.get_or_create(
                user=lecturer.user,
                defaults={'email_notifications': True, 'morning_reminder': True}
            )
            if prefs.morning_reminder:
                student_count = StudentUnit.objects.filter(unit=slot.unit).count()
                class_info = {
                    'unit_name': slot.unit.name,
                    'unit_code': slot.unit.code,
                    'venue_name': slot.venue.name,
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'week': slot.week_number,
                    'topic': slot.topic or 'Please set topic',
                    'expected_students': student_count,
                }
                msg_data = notification_engine.generate_class_reminder(class_info, 'lecturer')
                Notification.objects.create(
                    user=lecturer.user,
                    notification_type='morning_reminder',
                    channel='email',
                    title=msg_data['subject'],
                    message=msg_data['plain'],
                    data={
                        'html': msg_data.get('html'),
                        'sms': msg_data.get('sms'),
                        'slot_id': str(slot.pk),
                        'unit_id': str(slot.unit.pk),
                        'unit_code': slot.unit.code,
                        'class_time': f"{slot.day} {slot.time_slot}",
                        'venue': slot.venue.name,
                        'student_count': student_count
                    },
                    scheduled_for=scheduled_time_utc
                )
                notifications_created += 1

    return {
        'notifications_scheduled': notifications_created,
        'classes_tomorrow': tomorrow_slots.count(),
        'day': tomorrow_day,
        'week': current_week,
        'timestamp': scheduled_time_utc.isoformat()
    }


@shared_task
def send_pre_class_reminders():
    # Get current time in the system's local timezone
    local_tz = pytz.timezone(settings.TIME_ZONE)
    now_local = timezone.now().astimezone(local_tz)
    current_day = now_local.strftime('%A').lower()
    current_hour = now_local.hour

    time_slot_map = {
        7: '07:00-09:00', 8: '07:00-09:00',
        9: '09:00-11:00', 10: '09:00-11:00',
        11: '11:00-13:00', 12: '11:00-13:00',
        13: '13:00-15:00', 14: '13:00-15:00',
        15: '15:00-17:00', 16: '15:00-17:00',
        17: '17:00-19:00', 18: '17:00-19:00'
    }

    current_time_slot = time_slot_map.get(current_hour)
    if not current_time_slot:
        return {
            'sent': 0,
            'reason': 'Not within class hours',
            'local_time': now_local.isoformat(),
            'utc_time': timezone.now().isoformat()
        }

    current_week = now_local.isocalendar()[1]

    upcoming_slots = TimetableSlot.objects.filter(
        day=current_day,
        time_slot=current_time_slot,
        week_number=current_week
    ).select_related('unit', 'lecturer', 'venue', 'timetable')

    notification_engine = NotificationEngine()
    sent_count = 0

    for slot in upcoming_slots:
        # Notify students
        student_units = StudentUnit.objects.filter(unit=slot.unit).select_related('student__user')
        for su in student_units:
            student = su.student
            if not student or not student.user:
                continue

            prefs, _ = NotificationPreference.objects.get_or_create(
                user=student.user,
                defaults={
                    'pre_class_reminder': True,
                    'sms_notifications': True,
                    'email_notifications': True
                }
            )

            if prefs.pre_class_reminder:
                class_info = {
                    'unit_name': slot.unit.name,
                    'unit_code': slot.unit.code,
                    'lecturer_name': f"{slot.lecturer.user.first_name} {slot.lecturer.user.last_name}".strip(),
                    'venue_name': slot.venue.name,
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'topic': slot.topic or 'To be announced'
                }
                msg_data = notification_engine.generate_class_reminder(class_info, 'student')
                if student.user.phone_number and prefs.sms_notifications:
                    Notification.objects.create(
                        user=student.user,
                        notification_type='class_reminder',
                        channel='sms',
                        title=msg_data['subject'],
                        message=msg_data['sms'],
                        data={
                            'slot_id': str(slot.pk),
                            'urgent': True,
                            'minutes_to_class': 15
                        },
                        scheduled_for=timezone.now()
                    )
                else:
                    Notification.objects.create(
                        user=student.user,
                        notification_type='class_reminder',
                        channel='email' if prefs.email_notifications else 'push',
                        title=msg_data['subject'],
                        message=msg_data['plain'],
                        data={
                            'html': msg_data.get('html'),
                            'sms': msg_data.get('sms'),
                            'slot_id': str(slot.pk),
                            'urgent': True,
                            'minutes_to_class': 15
                        },
                        scheduled_for=timezone.now()
                    )
                sent_count += 1

        # Notify lecturer
        lecturer = slot.lecturer
        if lecturer and lecturer.user:
            prefs, _ = NotificationPreference.objects.get_or_create(
                user=lecturer.user,
                defaults={
                    'pre_class_reminder': True,
                    'sms_notifications': True,
                    'email_notifications': True
                }
            )

            if prefs.pre_class_reminder:
                student_count = StudentUnit.objects.filter(unit=slot.unit).count()
                class_info = {
                    'unit_name': slot.unit.name,
                    'unit_code': slot.unit.code,
                    'venue_name': slot.venue.name,
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'topic': slot.topic or 'Please set topic',
                    'expected_students': student_count
                }
                msg_data = notification_engine.generate_class_reminder(class_info, 'lecturer')
                if lecturer.user.phone_number and prefs.sms_notifications:
                    Notification.objects.create(
                        user=lecturer.user,
                        notification_type='class_reminder',
                        channel='sms',
                        title=msg_data['subject'],
                        message=msg_data['sms'],
                        data={
                            'slot_id': str(slot.pk),
                            'urgent': True,
                            'minutes_to_class': 15,
                            'student_count': student_count
                        },
                        scheduled_for=timezone.now()
                    )
                else:
                    Notification.objects.create(
                        user=lecturer.user,
                        notification_type='class_reminder',
                        channel='email',
                        title=msg_data['subject'],
                        message=msg_data['plain'],
                        data={
                            'html': msg_data.get('html'),
                            'sms': msg_data.get('sms'),
                            'slot_id': str(slot.pk),
                            'urgent': True,
                            'minutes_to_class': 15,
                            'student_count': student_count
                        },
                        scheduled_for=timezone.now()
                    )
                sent_count += 1

    return {
        'sent_reminders': sent_count,
        'time_slot': current_time_slot,
        'day': current_day,
        'week': current_week,
        'classes_found': upcoming_slots.count(),
        'local_time': now_local.isoformat(),
        'timestamp': timezone.now().isoformat()
    }


@shared_task
def check_venue_conflicts():
    now = timezone.now()
    next_hour = now + timedelta(hours=1)

    upcoming_events = SchoolEvent.objects.filter(
        start_datetime__gte=now,
        start_datetime__lte=next_hour
    ).select_related('venue')

    conflict_count = 0
    notifications_created = 0

    for event in upcoming_events:
        if not event.venue:
            continue

        event_week = event.start_datetime.isocalendar()[1]
        event_day = event.start_datetime.strftime('%A').lower()

        conflicting_slots = TimetableSlot.objects.filter(
            venue=event.venue,
            week_number=event_week,
            day=event_day
        ).select_related('unit', 'lecturer', 'timetable', 'lecturer__user')

        for slot in conflicting_slots:
            if slot.lecturer and slot.lecturer.user:
                Notification.objects.create(
                    user=slot.lecturer.user,
                    notification_type='venue_change',
                    channel='all',
                    title='⚠️ Venue Conflict Detected',
                    message=f'Venue {event.venue.name} has been booked for "{event.title}" during your {slot.unit.code} class at {slot.time_slot}.',
                    data={
                        'event_id': str(event.pk),
                        'slot_id': str(slot.pk),
                        'event_title': event.title,
                        'event_time': event.start_datetime.isoformat(),
                        'class_time': f"{slot.day} {slot.time_slot}",
                        'unit_code': slot.unit.code,
                        'venue': event.venue.name,
                        'conflict_type': 'venue_double_booking'
                    },
                    scheduled_for=now
                )
                notifications_created += 1

            student_units = StudentUnit.objects.filter(unit=slot.unit).select_related('student__user')
            for su in student_units:
                if su.student and su.student.user:
                    Notification.objects.create(
                        user=su.student.user,
                        notification_type='venue_change',
                        channel='email',
                        title='⚠️ Venue Change Alert',
                        message=f'Your {slot.unit.code} class may be affected by a venue conflict. Please check for updates.',
                        data={
                            'original_venue': event.venue.name,
                            'unit_code': slot.unit.code,
                            'class_time': f"{slot.day} {slot.time_slot}",
                            'conflict_type': 'venue_double_booking'
                        },
                        scheduled_for=now
                    )
                    notifications_created += 1

            conflict_count += 1

            SystemLog.objects.create(
                log_type='CONFLICT_DETECTED',
                user=None,
                action='Detected venue conflict',
                details={
                    'event_id': str(event.pk),
                    'slot_id': str(slot.pk),
                    'venue': event.venue.name,
                    'event_time': event.start_datetime.isoformat(),
                    'class_time': f"{slot.day} {slot.time_slot}",
                    'unit': slot.unit.code,
                    'severity': 'high'
                }
            )

    return {
        'conflicts_found': conflict_count,
        'notifications_created': notifications_created,
        'events_checked': upcoming_events.count(),
        'timestamp': now.isoformat()
    }


@shared_task
def cleanup_old_notifications():
    now = timezone.now()
    thirty_days_ago = now - timedelta(days=30)
    ninety_days_ago = now - timedelta(days=90)

    old_notifications = Notification.objects.filter(
        sent_at__isnull=False,
        created_at__lte=thirty_days_ago
    )
    archived_count = old_notifications.update(is_active=False)

    deleted_count, _ = Notification.objects.filter(
        is_active=False,
        created_at__lte=ninety_days_ago
    ).delete()

    logs_deleted, _ = SystemLog.objects.filter(
        created_at__lte=ninety_days_ago
    ).delete()

    return {
        'notifications_archived': archived_count,
        'notifications_deleted': deleted_count,
        'logs_deleted': logs_deleted,
        'timestamp': now.isoformat()
    }


@shared_task
def test_system_health():
    issues = []
    warnings = []

    try:
        user_count = CustomUser.objects.count()
        logger.info(f"Database health check: {user_count} users found")
    except Exception as e:
        issues.append(f"Database connection failed: {str(e)}")

    try:
        from django_redis import get_redis_connection
        redis = get_redis_connection("default")
        redis.ping()
        logger.info("Redis connection successful")
    except ImportError:
        warnings.append("Redis not configured")
    except Exception as e:
        issues.append(f"Redis connection failed: {str(e)}")

    try:
        admin_users = CustomUser.objects.filter(role='admin', is_active=True)
        if admin_users.exists():
            admin = admin_users.first()
            if admin and admin.email:
                send_mail(
                    'System Health Check',
                    f'This is an automated system health check.\n\nTimestamp: {timezone.now().isoformat()}\nStatus: OK',
                    settings.DEFAULT_FROM_EMAIL,
                    [admin.email],
                    fail_silently=True
                )
                logger.info(f"Test email sent to {admin.email}")
    except Exception as e:
        warnings.append(f"Email service issue: {str(e)}")

    try:
        import psutil
        disk_usage = psutil.disk_usage('/')
        if disk_usage.percent > 90:
            warnings.append(f"Disk space critical: {disk_usage.percent}% used")
        elif disk_usage.percent > 80:
            warnings.append(f"Disk space warning: {disk_usage.percent}% used")
    except ImportError:
        pass

    try:
        import psutil
        memory = psutil.virtual_memory()
        if memory.percent > 90:
            warnings.append(f"Memory usage critical: {memory.percent}%")
        elif memory.percent > 80:
            warnings.append(f"Memory usage warning: {memory.percent}%")
    except ImportError:
        pass

    try:
        from celery.app.control import Inspect
        inspect = Inspect(current_app)
        if inspect and hasattr(inspect, 'active'):
            active_workers = inspect.active()
            if active_workers is None:
                warnings.append("No active Celery workers detected (inspect returned None)")
            elif isinstance(active_workers, dict) and len(active_workers) == 0:
                warnings.append("No active Celery workers detected (empty response)")
            elif isinstance(active_workers, dict):
                worker_count = len(active_workers)
                logger.info(f"Active Celery workers: {worker_count}")
            else:
                warnings.append(f"Unexpected worker check response type: {type(active_workers)}")
        else:
            warnings.append("Celery inspect not available")
    except ImportError:
        warnings.append("Celery not properly configured")
    except Exception as e:
        warnings.append(f"Celery worker check failed: {str(e)}")

    if issues:
        admin_users = CustomUser.objects.filter(role='admin', is_active=True)
        for admin in admin_users:
            if admin and admin.email:
                try:
                    Notification.objects.create(
                        user=admin,
                        notification_type='system_alert',
                        channel='email',
                        title='🚨 System Health Alert',
                        message='System health check detected critical issues:\n\n' + '\n'.join(issues),
                        data={
                            'issues': issues,
                            'warnings': warnings,
                            'severity': 'critical',
                            'timestamp': timezone.now().isoformat()
                        },
                        scheduled_for=timezone.now()
                    )
                except Exception as e:
                    logger.error(f"Failed to create notification: {e}")
    elif warnings:
        admin_users = CustomUser.objects.filter(role='admin', is_active=True)
        for admin in admin_users:
            if admin and admin.email:
                try:
                    Notification.objects.create(
                        user=admin,
                        notification_type='system_alert',
                        channel='email',
                        title='⚠️ System Health Warning',
                        message='System health check detected warnings:\n\n' + '\n'.join(warnings),
                        data={
                            'issues': issues,
                            'warnings': warnings,
                            'severity': 'warning',
                            'timestamp': timezone.now().isoformat()
                        },
                        scheduled_for=timezone.now()
                    )
                except Exception as e:
                    logger.error(f"Failed to create notification: {e}")

    return {
        'issues': issues,
        'warnings': warnings,
        'timestamp': timezone.now().isoformat()
    }