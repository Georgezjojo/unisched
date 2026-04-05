# backend/scheduler_app/tests/test_tasks.py
"""
Unit tests for Celery tasks in the Timetable System.
"""
from django.test import TestCase
from unittest.mock import patch, MagicMock
from datetime import datetime, time, timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model

# Use relative imports
from ..tasks import (
    send_morning_reminders,
    send_pre_class_reminders,
    generate_timetable_task,
    send_scheduled_notifications,
    check_venue_conflicts,
    cleanup_old_notifications,
    test_system_health
)
from ..models import (
    Notification, TimetableSlot, Timetable,
    Unit, Lecturer, Venue, School, StudentUnit,
    Student, LecturerUnit
)

User = get_user_model()


class NotificationTaskTests(TestCase):
    """Test notification-related tasks."""
    
    def setUp(self):
        # Create test user
        self.user = User.objects.create_user(
            username='student1',
            email='student@university.edu',
            password='testpass123',
            role='student',
            first_name='Test',
            last_name='Student'
        )
        
        # Create test school
        self.school = School.objects.create(
            name='computing',
            code='TS'
        )
        
        # Create test venue
        self.venue = Venue.objects.create(
            name='Test Room',
            code='TR101',
            venue_type='lecture_hall',
            capacity=50,
            location='Main Building',
            school=self.school,
            facilities=['projector'],
            is_active=True
        )
        
        # Create test unit
        self.unit = Unit.objects.create(
            name='Test Unit',
            code='TEST101',
            course=None,  # optional – unit can exist without a course for testing
            unit_type='core',
            credit_hours=3,
            weekly_hours=3,
            semester=1,
            year_of_study=1
        )
        
        # Create test lecturer (department field removed)
        self.lecturer_user = User.objects.create_user(
            username='lecturer1',
            email='lecturer@university.edu',
            password='testpass123',
            role='lecturer'
        )
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            title='Dr.',
            max_weekly_hours=20
        )
        
        # Create test timetable
        self.timetable = Timetable.objects.create(
            name='Test Timetable',
            semester=1,
            academic_year='2024/2025',
            school=self.school,
            status='draft',
            generated_by=self.user
        )
        
        # Create timetable slot for today
        today = datetime.now().strftime('%A').lower()
        self.slot = TimetableSlot.objects.create(
            timetable=self.timetable,
            unit=self.unit,
            lecturer=self.lecturer,
            venue=self.venue,
            day=today,
            time_slot='09:00-11:00',
            week_number=1,
            topic='Test Lecture',
            is_cat=False,
            is_exam=False
        )
    
    @patch('scheduler_app.ai_scheduler.notification_engine.NotificationEngine.send_sms')
    @patch('scheduler_app.ai_scheduler.notification_engine.NotificationEngine.send_email')
    def test_send_scheduled_notifications(self, mock_email, mock_sms):
        """Test scheduled notification task."""
        # Create a test notification
        notification = Notification.objects.create(
            user=self.user,
            notification_type='class_reminder',
            channel='email',
            title='Test Notification',
            message='This is a test',
            priority='normal',
            scheduled_for=timezone.now() - timedelta(minutes=1),
            is_active=True
        )
        
        # Mock the send functions
        mock_email.return_value = (True, "Email sent")
        mock_sms.return_value = (True, "SMS sent")
        
        # Call the task
        result = send_scheduled_notifications()
        
        # Assertions
        self.assertIsInstance(result, dict)
        self.assertIn('sent', result)
        self.assertIn('failed', result)
        self.assertIn('skipped', result)
        
        # Refresh notification from DB
        notification.refresh_from_db()
    
    @patch('scheduler_app.ai_scheduler.notification_engine.NotificationEngine')
    def test_send_morning_reminders(self, mock_engine):
        """Test morning reminder task."""
        # Mock the notification engine
        mock_instance = MagicMock()
        mock_engine.return_value = mock_instance
        mock_instance.generate_class_reminder.return_value = {
            'plain': 'Test message',
            'html': '<p>Test</p>',
            'sms': 'Test SMS',
            'subject': 'Test Subject'
        }
        
        # Run the task
        result = send_morning_reminders()
        
        # Check result
        self.assertIsInstance(result, dict)
        self.assertIn('notifications_scheduled', result)
        self.assertIn('classes_tomorrow', result)
    
    @patch('scheduler_app.ai_scheduler.notification_engine.NotificationEngine')
    def test_send_pre_class_reminders(self, mock_engine):
        """Test pre-class reminder task."""
        # Mock the notification engine
        mock_instance = MagicMock()
        mock_engine.return_value = mock_instance
        mock_instance.generate_class_reminder.return_value = {
            'plain': 'Test message',
            'html': '<p>Test</p>',
            'sms': 'Test SMS',
            'subject': 'Test Subject'
        }
        
        # Run the task
        result = send_pre_class_reminders()
        
        # Check result
        self.assertIsInstance(result, dict)
        self.assertIn('sent_reminders', result)
        self.assertIn('classes_found', result)


class TimetableTaskTests(TestCase):
    """Test timetable-related tasks."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='admin1',
            email='admin@university.edu',
            password='testpass123',
            role='admin'
        )
        
        self.school = School.objects.create(
            name='computing',
            code='TS2'
        )
    
    @patch('scheduler_app.tasks.Notification.objects.create')
    def test_check_venue_conflicts(self, mock_notification_create):
        """Test venue conflict checking task."""
        # Mock notification creation
        mock_notification = MagicMock()
        mock_notification_create.return_value = mock_notification
        
        # Run conflict check
        result = check_venue_conflicts()
        
        # Should return dict
        self.assertIsInstance(result, dict)
        self.assertIn('conflicts_found', result)
        self.assertIn('events_checked', result)
    
    @patch('scheduler_app.ai_scheduler.genetic_algorithm.GeneticAlgorithmScheduler')
    def test_generate_timetable_task(self, mock_scheduler):
        """Test timetable generation task."""
        # Mock the scheduler
        mock_instance = MagicMock()
        mock_scheduler.return_value = mock_instance
        mock_instance.run.return_value = ([], 0.95)
        
        # Mock constraint solver
        with patch('scheduler_app.ai_scheduler.constraint_solver.ConstraintSolver') as mock_solver:
            mock_solver_instance = MagicMock()
            mock_solver.return_value = mock_solver_instance
            mock_solver_instance.apply_constraints.return_value = ([], [])
            
            # Call task
            data = {
                'school_id': str(self.school.school_id),
                'semester': 1,
                'academic_year': '2024/2025',
                'algorithm': 'genetic'
            }
            
            result = generate_timetable_task(data, self.user.pk)
            
            # Check result
            self.assertIsInstance(result, dict)
            self.assertIn('success', result)
            self.assertIn('message', result)


class CleanupTaskTests(TestCase):
    """Test data cleanup tasks."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@university.edu',
            password='testpass123'
        )
    
    def test_cleanup_old_notifications(self):
        """Test cleanup of old notifications."""
        # Create old notification (using is_active field)
        old_notification = Notification.objects.create(
            user=self.user,
            notification_type='test',
            channel='email',
            title='Old Notification',
            message='This is old',
            priority='normal',
            scheduled_for=timezone.now(),
            sent_at=timezone.now() - timedelta(days=31),
            is_active=True
        )
        
        # Create recent notification
        recent_notification = Notification.objects.create(
            user=self.user,
            notification_type='test',
            channel='email',
            title='Recent Notification',
            message='This is recent',
            priority='normal',
            scheduled_for=timezone.now(),
            sent_at=timezone.now() - timedelta(days=1),
            is_active=True
        )
        
        # Run cleanup
        result = cleanup_old_notifications()
        
        # Check result
        self.assertIsInstance(result, dict)
        self.assertIn('notifications_archived', result)
        self.assertIn('notifications_deleted', result)
    
    @patch('scheduler_app.tasks.Notification.objects.filter')
    def test_cleanup_with_mocks(self, mock_filter):
        """Test cleanup task with mocks."""
        # Mock the filter and update
        mock_queryset = MagicMock()
        mock_filter.return_value = mock_queryset
        mock_queryset.update.return_value = 5
        mock_queryset.delete.return_value = (3, {})
        
        # Run cleanup
        result = cleanup_old_notifications()
        
        # Check result
        self.assertIsInstance(result, dict)
        self.assertEqual(result.get('notifications_archived'), 5)
        self.assertEqual(result.get('notifications_deleted'), 3)


class ErrorHandlingTaskTests(TestCase):
    """Test error handling in tasks."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser2',
            email='test2@university.edu',
            password='testpass123'
        )
        
        self.school = School.objects.create(
            name='computing',
            code='TS3'
        )
    
    def test_generate_timetable_task_with_invalid_user(self):
        """Test timetable generation with invalid user."""
        data = {
            'school_id': str(self.school.school_id),
            'semester': 1,
            'academic_year': '2024/2025'
        }
        
        # Call with non-existent user ID
        result = generate_timetable_task(data, 99999)
        
        # Assertions
        self.assertIsInstance(result, dict)
        self.assertFalse(result.get('success', True))
        self.assertIn('error', result)
    
    def test_generate_timetable_task_with_invalid_school(self):
        """Test timetable generation with invalid school."""
        data = {
            'school_id': '00000000-0000-0000-0000-000000000000',  # Non-existent UUID
            'semester': 1,
            'academic_year': '2024/2025'
        }
        
        result = generate_timetable_task(data, self.user.pk)
        
        self.assertIsInstance(result, dict)
        self.assertFalse(result.get('success', True))
        self.assertIn('error', result)


class SystemHealthTaskTests(TestCase):
    """Test system health check task."""
    
    @patch('scheduler_app.tasks.psutil')
    @patch('scheduler_app.tasks.get_redis_connection')
    def test_test_system_health(self, mock_redis, mock_psutil):
        """Test system health check."""
        # Mock psutil
        mock_disk = MagicMock()
        mock_disk.percent = 50
        mock_psutil.disk_usage.return_value = mock_disk
        
        mock_memory = MagicMock()
        mock_memory.percent = 60
        mock_psutil.virtual_memory.return_value = mock_memory
        
        # Mock redis
        mock_redis_instance = MagicMock()
        mock_redis.return_value = mock_redis_instance
        mock_redis_instance.ping.return_value = True
        
        # Call the real task (dependencies are mocked)
        result = test_system_health()
        
        # Assertions
        self.assertIsInstance(result, dict)
        self.assertIn('healthy', result)
        self.assertIn('issues', result)
        self.assertIn('warnings', result)
        self.assertIn('timestamp', result)