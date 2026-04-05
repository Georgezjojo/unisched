# backend/scheduler_app/tests/test_serializers.py
"""
Unit tests for API serializers in the Timetable System.
"""
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from datetime import datetime, date
import json
from typing import Dict, Any, List, Union, cast

# Use relative imports
from ..serializers import (
    CustomUserSerializer, SchoolSerializer, DepartmentSerializer,
    CourseSerializer, UnitSerializer, LecturerSerializer, LecturerUnitSerializer,
    StudentSerializer, StudentUnitSerializer, VenueSerializer, TimetableSerializer,
    TimetableSlotSerializer, NotificationSerializer, NotificationPreferenceSerializer,
    SystemLogSerializer
)
from django.contrib.auth import get_user_model
from ..models import (
    School, Department, Course, Unit, Lecturer, LecturerUnit,
    Student, StudentUnit, Venue, Timetable, TimetableSlot,
    Notification, NotificationPreference, SystemLog, SchoolEvent,
    LecturerDepartment  # NEW import
)

User = get_user_model()


class CustomUserSerializerTests(TestCase):
    """Test CustomUserSerializer."""
    
    def setUp(self):
        self.user_data = {
            'username': 'testuser',
            'email': 'test@university.edu',
            'password': 'testpass123',
            'first_name': 'Test',
            'last_name': 'User',
            'role': 'student'
        }
    
    def test_valid_user_serialization(self):
        """Test serializing a valid user."""
        serializer = CustomUserSerializer(data=self.user_data)
        self.assertTrue(serializer.is_valid())
        
        user = serializer.save()
        self.assertEqual(user.email, 'test@university.edu')
        self.assertEqual(user.first_name, 'Test')
        # Use getattr to avoid type checking issues
        self.assertEqual(getattr(user, 'role', None), 'student')
        self.assertTrue(user.check_password('testpass123'))
    
    def test_invalid_email(self):
        """Test serialization with invalid email."""
        data = self.user_data.copy()
        data['email'] = 'invalid-email'
        
        serializer = CustomUserSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('email', serializer.errors)
    
    def test_missing_required_fields(self):
        """Test serialization with missing required fields."""
        data = {'email': 'test@university.edu'}  # Missing password, etc.
        
        serializer = CustomUserSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('password', serializer.errors)
    
    def test_update_user(self):
        """Test updating a user."""
        user = User.objects.create_user(
            username='olduser',
            email='old@university.edu',
            password='oldpass123',
            first_name='Old',
            last_name='Name'
        )
        
        update_data = {
            'first_name': 'New',
            'last_name': 'Name',
            'email': 'new@university.edu'
        }
        
        serializer = CustomUserSerializer(user, data=update_data, partial=True)
        self.assertTrue(serializer.is_valid())
        
        updated_user: User = serializer.save()  # type: ignore
        self.assertEqual(updated_user.first_name, 'New')
        self.assertEqual(updated_user.email, 'new@university.edu')


class SchoolSerializerTests(TestCase):
    """Test SchoolSerializer."""
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username='admin',
            email='admin@university.edu',
            password='adminpass123',
            role='admin'
        )
    
    def test_valid_school_serialization(self):
        """Test serializing a valid school."""
        data = {
            'name': 'computing',
            'code': 'SC',
            'dean': self.admin_user.pk
        }
        
        serializer = SchoolSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        
        school = cast(School, serializer.save())
        # Use getattr to avoid type checking issues
        self.assertEqual(getattr(school, 'get_name_display')(), 'School of Computing')
        self.assertEqual(school.code, 'SC')
    
    def test_school_code_uniqueness(self):
        """Test that school code must be unique."""
        School.objects.create(
            name='computing',
            code='SC',
            dean=self.admin_user
        )
        
        data = {
            'name': 'business',
            'code': 'SC',
            'dean': self.admin_user.pk
        }
        
        serializer = SchoolSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('code', serializer.errors)
    
    def test_school_with_departments(self):
        """Test school serialization with departments."""
        school = School.objects.create(
            name='computing',
            code='TS',
            dean=self.admin_user
        )
        
        # Create departments
        dept1 = Department.objects.create(
            name='Computer Science',
            code='CS',
            school=school
        )
        dept2 = Department.objects.create(
            name='Information Technology',
            code='IT',
            school=school
        )
        
        # Get the school instance with departments
        school_with_depts = School.objects.prefetch_related('departments').get(pk=school.pk)
        serializer = SchoolSerializer(school_with_depts)
        
        # Cast to Dict to help type checker
        data: Dict[str, Any] = dict(serializer.data)
        
        self.assertEqual(data['name'], 'computing')
        # Check that departments are in the data (may be under 'departments' key)
        self.assertTrue('departments' in data)
        self.assertEqual(len(data['departments']), 2)


class TimetableSlotSerializerTests(TestCase):
    """Test TimetableSlotSerializer."""
    
    def setUp(self):
        # Create admin user
        self.admin_user = User.objects.create_user(
            username='admin2',
            email='admin2@university.edu',
            password='adminpass123',
            role='admin'
        )
        
        # Create school
        self.school = School.objects.create(
            name='computing',
            code='TS',
            dean=self.admin_user
        )
        
        # Create department
        self.department = Department.objects.create(
            name='Computer Science',
            code='CS',
            school=self.school
        )
        
        # Create course
        self.course = Course.objects.create(
            name='Computer Science',
            code='CSC',
            department=self.department,
            level='3',
            duration_years=4
        )
        
        # Create unit
        self.unit = Unit.objects.create(
            name='Programming',
            code='CSC101',
            course=self.course,
            unit_type='core',
            credit_hours=3,
            weekly_hours=3,
            semester=1,
            year_of_study=1
        )
        
        # Create lecturer (department field removed)
        self.lecturer_user = User.objects.create_user(
            username='lecturer2',
            email='lecturer2@university.edu',
            password='testpass123',
            role='lecturer'
        )
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            title='Dr.',
            max_weekly_hours=20
        )
        # Optionally assign department via LecturerDepartment (not needed for these tests)
        
        # Create venue
        self.venue = Venue.objects.create(
            name='Room 101',
            code='R101',
            venue_type='lecture_hall',
            capacity=50,
            location='Main Building',
            school=self.school,
            facilities=['projector'],
            is_active=True
        )
        
        # Create timetable
        self.timetable = Timetable.objects.create(
            name='Test Timetable',
            semester=1,
            academic_year='2024/2025',
            school=self.school,
            status='draft',
            generated_by=self.admin_user
        )
    
    def test_valid_timetable_slot(self):
        """Test serializing a valid timetable slot."""
        data = {
            'timetable': str(self.timetable.timetable_id),
            'unit': str(self.unit.unit_id),
            'lecturer': str(self.lecturer.lecturer_id),
            'venue': str(self.venue.venue_id),
            'day': 'monday',
            'time_slot': '09:00-11:00',
            'week_number': 1,
            'topic': 'Introduction',
            'is_cat': False,
            'is_exam': False
        }
        
        serializer = TimetableSlotSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        
        slot = cast(TimetableSlot, serializer.save())
        self.assertEqual(slot.day, 'monday')
        self.assertEqual(slot.get_day_display(), 'Monday')
        self.assertEqual(slot.time_slot, '09:00-11:00')
        self.assertEqual(slot.topic, 'Introduction')
    
    def test_slot_with_optional_fields(self):
        """Test slot serialization with optional fields."""
        data = {
            'timetable': str(self.timetable.timetable_id),
            'unit': str(self.unit.unit_id),
            'lecturer': str(self.lecturer.lecturer_id),
            'venue': str(self.venue.venue_id),
            'day': 'wednesday',
            'time_slot': '14:00-16:00',
            'week_number': 5,
            'topic': 'Lab Session',
            'is_cat': True,
            'cat_type': 'cat1',
            'is_exam': False
        }
        
        serializer = TimetableSlotSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        
        slot = cast(TimetableSlot, serializer.save())
        self.assertEqual(slot.topic, 'Lab Session')
        self.assertTrue(slot.is_cat)
        self.assertEqual(slot.cat_type, 'cat1')


class NotificationSerializerTests(TestCase):
    """Test NotificationSerializer."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser2',
            email='user@university.edu',
            password='testpass123'
        )
    
    def test_valid_notification(self):
        """Test serializing a valid notification."""
        from django.utils import timezone
        data = {
            'user': self.user.pk,
            'notification_type': 'class_reminder',
            'channel': 'email',
            'title': 'Class Reminder',
            'message': 'You have class in 15 minutes',
            'priority': 'normal',
            'scheduled_for': timezone.now(),
            'is_active': True
        }
        
        serializer = NotificationSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        
        notification = cast(Notification, serializer.save())
        self.assertEqual(notification.title, 'Class Reminder')
        self.assertEqual(notification.priority, 'normal')
        self.assertFalse(notification.read)


class VenueSerializerTests(TestCase):
    """Test VenueSerializer."""
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username='admin3',
            email='admin3@university.edu',
            password='adminpass123',
            role='admin'
        )
        self.school = School.objects.create(
            name='computing',
            code='TS2',
            dean=self.admin_user
        )
    
    def test_valid_venue(self):
        """Test serializing a valid venue."""
        data = {
            'name': 'Lecture Hall 1',
            'code': 'LH1',
            'venue_type': 'lecture_hall',
            'capacity': 100,
            'location': 'Main Building',
            'school': str(self.school.school_id),
            'facilities': ['projector', 'whiteboard'],
            'is_active': True
        }
        
        serializer = VenueSerializer(data=data)
        self.assertTrue(serializer.is_valid())
        
        venue = serializer.save()
        self.assertIsNotNone(venue)
        # Cast to Venue to help type checker
        venue_obj = cast(Venue, venue)
        self.assertEqual(venue_obj.name, 'Lecture Hall 1')
        self.assertEqual(venue_obj.capacity, 100)
        self.assertTrue('projector' in venue_obj.facilities)
    
    def test_invalid_capacity(self):
        """Test venue with invalid capacity."""
        data = {
            'name': 'Test Room',
            'code': 'TR1',
            'venue_type': 'lecture_hall',
            'capacity': -10,
            'location': 'Main Building',
            'school': str(self.school.school_id),
            'is_active': True
        }
        
        serializer = VenueSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('capacity', serializer.errors)
    
    def test_venue_code_uniqueness(self):
        """Test that venue code must be unique."""
        Venue.objects.create(
            name='Existing Room',
            code='ER1',
            venue_type='lecture_hall',
            capacity=50,
            location='Main Building',
            school=self.school
        )
        
        data = {
            'name': 'New Room',
            'code': 'ER1',
            'venue_type': 'lab',
            'capacity': 30,
            'location': 'Lab Building',
            'school': str(self.school.school_id),
            'is_active': True
        }
        
        serializer = VenueSerializer(data=data)
        self.assertFalse(serializer.is_valid())
        self.assertIn('code', serializer.errors)


class IntegrationSerializationTests(TestCase):
    """Test integration between related serializers."""
    
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username='admin4',
            email='admin4@university.edu',
            password='adminpass123',
            role='admin'
        )
    
    def test_timetable_with_slots(self):
        """Test timetable serialization with nested slots."""
        # Create test data
        school = School.objects.create(
            name='computing',
            code='TS3',
            dean=self.admin_user
        )
        
        department = Department.objects.create(
            name='Computer Science',
            code='CS3',
            school=school
        )
        
        course = Course.objects.create(
            name='Computer Science',
            code='CSC3',
            department=department,
            level='3',
            duration_years=4
        )
        
        unit = Unit.objects.create(
            name='Programming',
            code='CSC301',
            course=course,
            unit_type='core',
            credit_hours=3,
            weekly_hours=3,
            semester=1,
            year_of_study=1
        )
        
        lecturer_user = User.objects.create_user(
            username='lecturer3',
            email='lecturer3@university.edu',
            password='testpass123',
            role='lecturer'
        )
        lecturer = Lecturer.objects.create(
            user=lecturer_user,
            title='Dr.',
            max_weekly_hours=20
        )
        # No department assignment needed for this test
        
        venue = Venue.objects.create(
            name='Test Room',
            code='TR101',
            venue_type='lecture_hall',
            capacity=50,
            location='Main Building',
            school=school,
            facilities=['projector'],
            is_active=True
        )
        
        timetable = Timetable.objects.create(
            name='Test Timetable',
            semester=1,
            academic_year='2024/2025',
            school=school,
            status='draft',
            generated_by=self.admin_user
        )
        
        # Create slots
        slot1 = TimetableSlot.objects.create(
            timetable=timetable,
            unit=unit,
            lecturer=lecturer,
            venue=venue,
            day='monday',
            time_slot='09:00-11:00',
            week_number=1,
            topic='Introduction',
            is_cat=False,
            is_exam=False
        )
        slot2 = TimetableSlot.objects.create(
            timetable=timetable,
            unit=unit,
            lecturer=lecturer,
            venue=venue,
            day='wednesday',
            time_slot='14:00-16:00',
            week_number=1,
            topic='Lab Session',
            is_cat=False,
            is_exam=False
        )
        
        # Get the timetable with prefetched slots
        timetable_with_slots = Timetable.objects.prefetch_related('slots').get(pk=timetable.pk)
        serializer = TimetableSerializer(timetable_with_slots)
        
        # Cast to Dict to help type checker
        data: Dict[str, Any] = cast(Dict[str, Any], serializer.data)
        
        self.assertEqual(data['name'], 'Test Timetable')
        self.assertTrue('timetable_id' in data)
        
        # Get slots through reverse relation
        slots = TimetableSlot.objects.filter(timetable=timetable)
        self.assertEqual(slots.count(), 2)