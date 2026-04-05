# backend/scheduler_app/tests/test_models.py
"""
Unit tests for database models in the Timetable System.
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from scheduler_app.models import (
    School, Department, Course, Unit, Lecturer, LecturerUnit,
    LecturerDepartment,  # NEW import
    Student, StudentUnit, Venue, Timetable, TimetableSlot,
    SchoolEvent, Notification, NotificationPreference, SystemLog
)
from django.core.exceptions import ValidationError
from datetime import datetime, timedelta, date
import uuid
from typing import TYPE_CHECKING

# This helps Pylance understand Django model attributes
if TYPE_CHECKING:
    from scheduler_app.models import CustomUser
    from django.db.models.manager import Manager

    class _CustomUser(CustomUser):
        role: str
        user_id: uuid.UUID

    class _School(School):
        departments: Manager
        venues: Manager
        timetables: Manager
        events: Manager
        def get_name_display(self) -> str: ...

    class _Department(Department):
        courses: Manager
        lecturer_assignments: Manager  # through LecturerDepartment

    class _Course(Course):
        units: Manager
        students: Manager
        def get_level_display(self) -> str: ...

    class _Unit(Unit):
        qualified_lecturers: Manager
        enrolled_students: Manager
        timetable_slots: Manager

    class _Lecturer(Lecturer):
        teachable_units: Manager
        timetable_slots: Manager
        department_assignments: Manager  # through LecturerDepartment

    class _Student(Student):
        enrolled_units: Manager

    class _TimetableSlot(TimetableSlot):
        def get_day_display(self) -> str: ...

User = get_user_model()


class ModelTests(TestCase):
    """Test cases for all database models."""

    def setUp(self):
        """Set up test data."""
        # Create users first - with username
        self.admin_user = User.objects.create_user(
            username="admin",
            email="admin@university.edu",
            password="testpass123",
            role="admin",
            first_name="Admin",
            last_name="User"
        )

        self.lecturer_user = User.objects.create_user(
            username="lecturer",
            email="lecturer@university.edu",
            password="testpass123",
            role="lecturer",
            first_name="John",
            last_name="Doe",
            phone_number="+1234567890"
        )

        self.student_user = User.objects.create_user(
            username="student",
            email="student@university.edu",
            password="testpass123",
            role="student",
            first_name="Jane",
            last_name="Smith",
            phone_number="+0987654321"
        )

        # Create school
        self.school = School.objects.create(
            name="computing",
            code="SCIT",
            dean=self.admin_user
        )

        # Create department
        self.department = Department.objects.create(
            name="Computer Science",
            code="CS",
            school=self.school,
            hod=self.admin_user,
            timetabler=self.admin_user
        )

        # Create course
        self.course = Course.objects.create(
            name="Bachelor of Science in Computer Science",
            code="BSC-CS",
            department=self.department,
            level="3",
            duration_years=4
        )

        # Create unit
        self.unit = Unit.objects.create(
            name="Introduction to Programming",
            code="CSC101",
            course=self.course,
            unit_type="core",
            credit_hours=3,
            weekly_hours=3,
            semester=1,
            year_of_study=1
        )

        # Create lecturer (without department field – now many‑to‑many)
        self.lecturer = Lecturer.objects.create(
            user=self.lecturer_user,
            title="Dr.",
            specialization="Artificial Intelligence",
            max_weekly_hours=20,
            office_location="Room 301",
            availability_matrix={
                "monday": {"09:00-11:00": True, "11:00-13:00": True},
                "tuesday": {"09:00-11:00": True, "11:00-13:00": True}
            }
        )

        # Create LecturerDepartment entry (primary department)
        self.lecturer_dept = LecturerDepartment.objects.create(
            lecturer=self.lecturer,
            department=self.department,
            is_primary=True
        )

        # Create lecturer-unit relationship
        self.lecturer_unit = LecturerUnit.objects.create(
            lecturer=self.lecturer,
            unit=self.unit,
            preference_score=5,
            is_primary=True
        )

        # Create student
        self.student = Student.objects.create(
            user=self.student_user,
            registration_number="CS/001/2020",
            course=self.course,
            year_of_study=1,
            current_semester=1,
            enrollment_date=date(2020, 9, 1)
        )

        # Create student-unit relationship
        self.student_unit = StudentUnit.objects.create(
            student=self.student,
            unit=self.unit,
            status="registered"
        )

        # Create venue
        self.venue = Venue.objects.create(
            name="Room 101",
            code="R101",
            venue_type="lecture_hall",
            capacity=50,
            location="Main Building, Floor 1",
            school=self.school,
            facilities=["projector", "whiteboard"],
            is_active=True
        )

        # Create timetable
        self.timetable = Timetable.objects.create(
            name="Semester 1 Timetable 2024",
            semester=1,
            academic_year="2024/2025",
            school=self.school,
            status="draft",
            generated_by=self.admin_user,
            constraints_applied={
                "hard": ["no_double_booking", "venue_capacity"],
                "soft": ["workload_balance"]
            }
        )

    def test_user_creation(self):
        """Test User model creation."""
        self.assertEqual(self.admin_user.email, "admin@university.edu")
        self.assertEqual(getattr(self.admin_user, 'role', None), "admin")
        self.assertEqual(self.admin_user.get_full_name(), "Admin User")
        self.assertIsNotNone(getattr(self.admin_user, 'user_id', None))

    def test_school_creation(self):
        """Test School model creation."""
        self.assertEqual(self.school.get_name_display(), "School of Computing")
        self.assertEqual(self.school.code, "SCIT")
        self.assertEqual(self.school.dean, self.admin_user)

    def test_department_creation(self):
        """Test Department model creation."""
        self.assertEqual(self.department.name, "Computer Science")
        self.assertEqual(self.department.code, "CS")
        self.assertEqual(self.department.school, self.school)
        self.assertEqual(self.department.hod, self.admin_user)

    def test_course_creation(self):
        """Test Course model creation."""
        self.assertEqual(self.course.name, "Bachelor of Science in Computer Science")
        self.assertEqual(self.course.code, "BSC-CS")
        self.assertEqual(self.course.duration_years, 4)
        self.assertEqual(self.course.get_level_display(), "Level 300")

    def test_unit_creation(self):
        """Test Unit model creation."""
        self.assertEqual(self.unit.code, "CSC101")
        self.assertEqual(self.unit.name, "Introduction to Programming")
        self.assertEqual(self.unit.credit_hours, 3)
        self.assertEqual(self.unit.weekly_hours, 3)
        self.assertEqual(self.unit.semester, 1)
        self.assertEqual(self.unit.year_of_study, 1)

    def test_lecturer_creation(self):
        """Test Lecturer model creation."""
        self.assertEqual(self.lecturer.user.email, "lecturer@university.edu")
        self.assertEqual(self.lecturer.title, "Dr.")
        self.assertEqual(self.lecturer.specialization, "Artificial Intelligence")
        self.assertEqual(self.lecturer.max_weekly_hours, 20)
        self.assertEqual(self.lecturer.office_location, "Room 301")
        self.assertIsInstance(self.lecturer.availability_matrix, dict)

        # Test primary department method
        primary = self.lecturer.primary_department()
        self.assertEqual(primary, self.department)

        # Test many‑to‑many access
        self.assertIn(self.department, self.lecturer.departments.all())
        self.assertEqual(self.lecturer.departments.count(), 1)

    def test_lecturer_department_creation(self):
        """Test LecturerDepartment (through) model."""
        self.assertEqual(self.lecturer_dept.lecturer, self.lecturer)
        self.assertEqual(self.lecturer_dept.department, self.department)
        self.assertTrue(self.lecturer_dept.is_primary)
        self.assertIsNotNone(self.lecturer_dept.assigned_at)

        # Test reverse relation from department
        self.assertIn(self.lecturer, self.department.lecturers.all())

    def test_lecturer_unit_relationship(self):
        """Test LecturerUnit model."""
        self.assertEqual(self.lecturer_unit.lecturer, self.lecturer)
        self.assertEqual(self.lecturer_unit.unit, self.unit)
        self.assertEqual(self.lecturer_unit.preference_score, 5)
        self.assertTrue(self.lecturer_unit.is_primary)

        # Test reverse relations using the related_name
        self.assertIn(self.lecturer_unit, getattr(self.lecturer, 'teachable_units').all())
        self.assertIn(self.lecturer_unit, getattr(self.unit, 'qualified_lecturers').all())

    def test_student_creation(self):
        """Test Student model creation."""
        self.assertEqual(self.student.user.email, "student@university.edu")
        self.assertEqual(self.student.registration_number, "CS/001/2020")
        self.assertEqual(self.student.course, self.course)
        self.assertEqual(self.student.year_of_study, 1)
        self.assertEqual(self.student.current_semester, 1)

    def test_student_unit_relationship(self):
        """Test StudentUnit model."""
        self.assertEqual(self.student_unit.student, self.student)
        self.assertEqual(self.student_unit.unit, self.unit)
        self.assertEqual(self.student_unit.status, "registered")

        # Test reverse relations using the related_name
        self.assertIn(self.student_unit, getattr(self.student, 'enrolled_units').all())
        self.assertIn(self.student_unit, getattr(self.unit, 'enrolled_students').all())

    def test_venue_creation(self):
        """Test Venue model creation."""
        self.assertEqual(self.venue.name, "Room 101")
        self.assertEqual(self.venue.code, "R101")
        self.assertEqual(self.venue.venue_type, "lecture_hall")
        self.assertEqual(self.venue.capacity, 50)
        self.assertEqual(self.venue.location, "Main Building, Floor 1")
        self.assertEqual(self.venue.school, self.school)
        self.assertIn("projector", self.venue.facilities)
        self.assertTrue(self.venue.is_active)

    def test_timetable_creation(self):
        """Test Timetable model creation."""
        self.assertEqual(self.timetable.name, "Semester 1 Timetable 2024")
        self.assertEqual(self.timetable.semester, 1)
        self.assertEqual(self.timetable.academic_year, "2024/2025")
        self.assertEqual(self.timetable.status, "draft")
        self.assertEqual(self.timetable.generated_by, self.admin_user)
        self.assertIn("hard", self.timetable.constraints_applied)

    def test_timetable_slot_creation(self):
        """Test TimetableSlot model creation."""
        slot = TimetableSlot.objects.create(
            timetable=self.timetable,
            unit=self.unit,
            lecturer=self.lecturer,
            venue=self.venue,
            day="monday",
            time_slot="09:00-11:00",
            week_number=1,
            topic="Introduction to Python",
            is_cat=False,
            is_exam=False
        )

        self.assertEqual(slot.timetable, self.timetable)
        self.assertEqual(slot.unit, self.unit)
        self.assertEqual(slot.lecturer, self.lecturer)
        self.assertEqual(slot.venue, self.venue)
        self.assertEqual(slot.day, "monday")
        self.assertEqual(slot.get_day_display(), "Monday")
        self.assertEqual(slot.time_slot, "09:00-11:00")
        self.assertEqual(slot.week_number, 1)
        self.assertEqual(slot.topic, "Introduction to Python")

    def test_school_event_creation(self):
        """Test SchoolEvent model creation."""
        event = SchoolEvent.objects.create(
            title="Career Fair",
            event_type="conference",
            venue=self.venue,
            school=self.school,
            start_datetime=datetime.now(),
            end_datetime=datetime.now() + timedelta(hours=6),
            organizer=self.admin_user,
            description="Annual career fair for students",
            status="scheduled"
        )

        self.assertEqual(event.title, "Career Fair")
        self.assertEqual(event.event_type, "conference")
        self.assertEqual(event.venue, self.venue)
        self.assertEqual(event.school, self.school)
        self.assertEqual(event.organizer, self.admin_user)
        self.assertEqual(event.status, "scheduled")

    def test_notification_creation(self):
        """Test Notification model creation."""
        notification = Notification.objects.create(
            user=self.student_user,
            notification_type="class_reminder",
            channel="email",
            title="Class Reminder: CSC101",
            message="Your CSC101 class starts in 30 minutes at Room 101.",
            priority="normal",
            data={"unit_code": "CSC101", "venue": "Room 101"},
            scheduled_for=datetime.now(),
            is_active=True
        )

        self.assertEqual(notification.user, self.student_user)
        self.assertEqual(notification.notification_type, "class_reminder")
        self.assertEqual(notification.title, "Class Reminder: CSC101")
        self.assertEqual(notification.priority, "normal")
        self.assertFalse(notification.read)

    def test_notification_preference_creation(self):
        """Test NotificationPreference model creation."""
        prefs = NotificationPreference.objects.create(
            user=self.student_user,
            email_notifications=True,
            sms_notifications=False,
            push_notifications=True,
            morning_reminder=True,
            pre_class_reminder=True,
            venue_change_alerts=True,
            timetable_update_alerts=True
        )

        self.assertEqual(prefs.user, self.student_user)
        self.assertTrue(prefs.email_notifications)
        self.assertFalse(prefs.sms_notifications)
        self.assertTrue(prefs.morning_reminder)

    def test_system_log_creation(self):
        """Test SystemLog model creation."""
        log = SystemLog.objects.create(
            log_type="TIMETABLE_GENERATION",
            user=self.admin_user,
            action="Generated timetable",
            details={"timetable_id": str(self.timetable.timetable_id)},
            ip_address="127.0.0.1"
        )

        self.assertEqual(log.log_type, "TIMETABLE_GENERATION")
        self.assertEqual(log.user, self.admin_user)
        self.assertEqual(log.action, "Generated timetable")
        self.assertEqual(log.ip_address, "127.0.0.1")

    def test_unique_constraints(self):
        """Test unique constraints on models."""
        # Try to create duplicate unit code
        with self.assertRaises(Exception):
            Unit.objects.create(
                name="Different Name",
                code="CSC101",  # Same as existing
                course=self.course,
                unit_type="core",
                credit_hours=3,
                weekly_hours=3,
                semester=1,
                year_of_study=1
            )

        # Try to create duplicate venue code
        with self.assertRaises(Exception):
            Venue.objects.create(
                name="Different Room",
                code="R101",  # Same as existing
                venue_type="lab",
                capacity=30,
                location="Different",
                school=self.school
            )

    def test_string_representations(self):
        """Test string representations of models."""
        self.assertIsInstance(str(self.school), str)
        self.assertIsInstance(str(self.department), str)
        self.assertIsInstance(str(self.course), str)
        self.assertIsInstance(str(self.unit), str)
        self.assertIsInstance(str(self.lecturer), str)
        self.assertIsInstance(str(self.student), str)
        self.assertIsInstance(str(self.venue), str)
        self.assertIsInstance(str(self.timetable), str)

    def test_relationships(self):
        """Test model relationships."""
        # School -> Departments
        self.assertIn(self.department, getattr(self.school, 'departments').all())

        # Department -> Courses
        self.assertIn(self.course, getattr(self.department, 'courses').all())

        # Course -> Units
        self.assertIn(self.unit, getattr(self.course, 'units').all())

        # Lecturer -> Departments (via through model)
        self.assertIn(self.department, self.lecturer.departments.all())

        # Lecturer -> Units (through LecturerUnit)
        lecturer_units = [lu.unit for lu in getattr(self.lecturer, 'teachable_units').all()]
        self.assertIn(self.unit, lecturer_units)

        # Student -> Units (through StudentUnit)
        student_units = [su.unit for su in getattr(self.student, 'enrolled_units').all()]
        self.assertIn(self.unit, student_units)

        # School -> Venues
        self.assertIn(self.venue, getattr(self.school, 'venues').all())

    def tearDown(self):
        """Clean up after tests."""
        User.objects.all().delete()
        School.objects.all().delete()
        Department.objects.all().delete()
        Course.objects.all().delete()
        Unit.objects.all().delete()
        Lecturer.objects.all().delete()
        LecturerUnit.objects.all().delete()
        LecturerDepartment.objects.all().delete()
        Student.objects.all().delete()
        StudentUnit.objects.all().delete()
        Venue.objects.all().delete()
        Timetable.objects.all().delete()
        TimetableSlot.objects.all().delete()
        SchoolEvent.objects.all().delete()
        Notification.objects.all().delete()
        NotificationPreference.objects.all().delete()
        SystemLog.objects.all().delete()


class ModelSignalTests(TestCase):
    """Test model signals."""

    def test_user_profile_creation_signal(self):
        """Test that appropriate profile is created when user is created."""
        # Create a student user - Student profile should NOT be auto-created
        # (since it requires additional fields)
        student_user = User.objects.create_user(
            username="newstudent",
            email="newstudent@university.edu",
            password="testpass123",
            role="student",
            first_name="New",
            last_name="Student"
        )

        # Student profile should not exist without additional data
        self.assertFalse(hasattr(student_user, 'student_profile'))

        # Create a lecturer user - Lecturer profile should NOT be auto-created
        # (since it requires additional fields)
        lecturer_user = User.objects.create_user(
            username="newlecturer",
            email="newlecturer@university.edu",
            password="testpass123",
            role="lecturer",
            first_name="New",
            last_name="Lecturer"
        )

        # Lecturer profile should not exist without additional data
        self.assertFalse(hasattr(lecturer_user, 'lecturer_profile'))

        # Notification preferences should be auto-created
        self.assertTrue(hasattr(student_user, 'notification_preferences'))
        self.assertTrue(hasattr(lecturer_user, 'notification_preferences'))