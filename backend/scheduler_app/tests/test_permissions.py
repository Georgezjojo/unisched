# backend/scheduler_app/tests/test_permissions.py
"""
Unit tests for permission classes in the Timetable System.
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from unittest.mock import Mock, MagicMock

from ..models import (
    School, Department, Course, Unit, Lecturer, Student, Venue,
    Timetable, TimetableSlot, LecturerDepartment
)
from ..views.permissions import (
    IsAdmin,
    IsTimetableHead,
    IsSchoolTimetabler,
    IsHOD,
    IsDean,
    IsLecturer,
    IsStudent,
    IsAdminOrHOD,
    IsAdminOrHODOrSelf,
    CanGenerateTimetable,
    CanViewTimetable,
    CanSendNotifications,
    IsDepartmentHOD,
    IsSchoolTimetablerForSchool,
    CanUploadMaterials,
    ReadOnly,
    IsOwnerOrReadOnly,
    IsAdminOrReadOnly,
    IsAdminOrHODOrReadOnly,
)

User = get_user_model()


class BasePermissionTestCase(TestCase):
    """Base class with common setup for permission tests."""

    @classmethod
    def setUpTestData(cls):
        # Create users with different roles
        cls.admin_user = User.objects.create_user(
            username='admin', email='admin@test.edu', password='pass',
            role='admin', first_name='Admin', last_name='User'
        )
        cls.timetable_head_user = User.objects.create_user(
            username='tt_head', email='tt_head@test.edu', password='pass',
            role='timetable_head', first_name='TT', last_name='Head'
        )
        cls.school_timetabler_user = User.objects.create_user(
            username='school_tt', email='school_tt@test.edu', password='pass',
            role='school_timetabler', first_name='School', last_name='Timetabler'
        )
        cls.hod_user = User.objects.create_user(
            username='hod', email='hod@test.edu', password='pass',
            role='hod', first_name='HOD', last_name='User'
        )
        cls.dean_user = User.objects.create_user(
            username='dean', email='dean@test.edu', password='pass',
            role='dean', first_name='Dean', last_name='User'
        )
        cls.lecturer_user = User.objects.create_user(
            username='lecturer', email='lecturer@test.edu', password='pass',
            role='lecturer', first_name='Lecturer', last_name='User'
        )
        cls.student_user = User.objects.create_user(
            username='student', email='student@test.edu', password='pass',
            role='student', first_name='Student', last_name='User'
        )
        cls.other_user = User.objects.create_user(
            username='other', email='other@test.edu', password='pass',
            role='student', first_name='Other', last_name='User'
        )

        # Create a school
        cls.school = School.objects.create(
            name='computing', code='SC', dean=cls.dean_user
        )

        # Create a department
        cls.department = Department.objects.create(
            name='Computer Science', code='CS', school=cls.school,
            hod=cls.hod_user, timetabler=cls.school_timetabler_user
        )

        # Create another department in the same school
        cls.department2 = Department.objects.create(
            name='Information Technology', code='IT', school=cls.school
        )

        # Create a course
        cls.course = Course.objects.create(
            name='BSc CS', code='BSC-CS', department=cls.department,
            level='3', duration_years=4
        )

        # Create a unit
        cls.unit = Unit.objects.create(
            name='Programming', code='CSC101', course=cls.course,
            unit_type='core', credit_hours=3, weekly_hours=3,
            semester=1, year_of_study=1
        )

        # Create lecturer profile
        cls.lecturer = Lecturer.objects.create(
            user=cls.lecturer_user, title='Dr.', max_weekly_hours=20
        )
        # Assign lecturer to department (primary)
        cls.lecturer_dept = LecturerDepartment.objects.create(
            lecturer=cls.lecturer, department=cls.department, is_primary=True
        )

        # Create student profile
        cls.student = Student.objects.create(
            user=cls.student_user, registration_number='CS001',
            course=cls.course, year_of_study=1, current_semester=1,
            enrollment_date='2024-01-01'
        )

        # Create a venue
        cls.venue = Venue.objects.create(
            name='Room 101', code='R101', venue_type='lecture_hall',
            capacity=50, location='Main', school=cls.school,
            facilities=[], is_active=True
        )

        # Create a timetable
        cls.timetable = Timetable.objects.create(
            name='Test Timetable', semester=1, academic_year='2024/2025',
            school=cls.school, status='draft', generated_by=cls.admin_user
        )

        # Create a timetable slot
        cls.slot = TimetableSlot.objects.create(
            timetable=cls.timetable, unit=cls.unit, lecturer=cls.lecturer,
            venue=cls.venue, day='monday', time_slot='09:00-11:00',
            week_number=1, topic='Test'
        )


class TestIsAdmin(BasePermissionTestCase):
    def test_admin_has_permission(self):
        request = Mock(user=self.admin_user)
        self.assertTrue(IsAdmin().has_permission(request, None))

    def test_non_admin_no_permission(self):
        for user in [self.timetable_head_user, self.school_timetabler_user,
                     self.hod_user, self.dean_user, self.lecturer_user,
                     self.student_user]:
            request = Mock(user=user)
            self.assertFalse(IsAdmin().has_permission(request, None))

    def test_object_permission(self):
        request = Mock(user=self.admin_user)
        self.assertTrue(IsAdmin().has_object_permission(request, None, object()))


class TestIsTimetableHead(BasePermissionTestCase):
    def test_timetable_head_has_permission(self):
        request = Mock(user=self.timetable_head_user)
        self.assertTrue(IsTimetableHead().has_permission(request, None))

    def test_others_no_permission(self):
        for user in [self.admin_user, self.school_timetabler_user,
                     self.hod_user, self.dean_user, self.lecturer_user,
                     self.student_user]:
            request = Mock(user=user)
            self.assertFalse(IsTimetableHead().has_permission(request, None))


class TestIsSchoolTimetabler(BasePermissionTestCase):
    def test_school_timetabler_has_permission_with_school_id_in_kwargs(self):
        request = Mock(user=self.school_timetabler_user)
        view = Mock(kwargs={'school_id': str(self.school.id)})
        self.assertTrue(IsSchoolTimetabler().has_permission(request, view))

    def test_school_timetabler_has_permission_with_school_id_in_data(self):
        request = Mock(user=self.school_timetabler_user, data={'school_id': str(self.school.id)})
        view = Mock(kwargs={})
        self.assertTrue(IsSchoolTimetabler().has_permission(request, view))

    def test_school_timetabler_no_permission_for_wrong_school(self):
        request = Mock(user=self.school_timetabler_user, data={'school_id': '999'})
        view = Mock(kwargs={})
        self.assertFalse(IsSchoolTimetabler().has_permission(request, view))

    def test_others_no_permission(self):
        for user in [self.admin_user, self.timetable_head_user,
                     self.hod_user, self.dean_user, self.lecturer_user,
                     self.student_user]:
            request = Mock(user=user, data={'school_id': str(self.school.id)})
            view = Mock(kwargs={})
            self.assertFalse(IsSchoolTimetabler().has_permission(request, view))

    def test_object_permission_for_school(self):
        request = Mock(user=self.school_timetabler_user)
        view = Mock()
        self.assertTrue(IsSchoolTimetabler().has_object_permission(
            request, view, self.school
        ))
        self.assertFalse(IsSchoolTimetabler().has_object_permission(
            request, view, School.objects.create(name='business', code='BUS')
        ))

    def test_object_permission_for_department(self):
        request = Mock(user=self.school_timetabler_user)
        view = Mock()
        self.assertTrue(IsSchoolTimetabler().has_object_permission(
            request, view, self.department
        ))
        self.assertFalse(IsSchoolTimetabler().has_object_permission(
            request, view, self.department2
        ))

    def test_object_permission_for_course(self):
        request = Mock(user=self.school_timetabler_user)
        view = Mock()
        self.assertTrue(IsSchoolTimetabler().has_object_permission(
            request, view, self.course
        ))
        other_course = Course.objects.create(
            name='Other', code='OTH', department=self.department2,
            level='1', duration_years=3
        )
        self.assertFalse(IsSchoolTimetabler().has_object_permission(
            request, view, other_course
        ))

    def test_object_permission_for_venue(self):
        request = Mock(user=self.school_timetabler_user)
        view = Mock()
        self.assertTrue(IsSchoolTimetabler().has_object_permission(
            request, view, self.venue
        ))
        other_venue = Venue.objects.create(
            name='Other', code='OTH', school=School.objects.create(name='business', code='BUS')
        )
        self.assertFalse(IsSchoolTimetabler().has_object_permission(
            request, view, other_venue
        ))


class TestIsHOD(BasePermissionTestCase):
    def test_hod_has_permission_with_department_id_in_kwargs(self):
        request = Mock(user=self.hod_user)
        view = Mock(kwargs={'department_id': str(self.department.id)})
        self.assertTrue(IsHOD().has_permission(request, view))

    def test_hod_has_permission_with_department_id_in_data(self):
        request = Mock(user=self.hod_user, data={'department_id': str(self.department.id)})
        view = Mock(kwargs={})
        self.assertTrue(IsHOD().has_permission(request, view))

    def test_hod_no_permission_for_wrong_department(self):
        request = Mock(user=self.hod_user, data={'department_id': '999'})
        view = Mock(kwargs={})
        self.assertFalse(IsHOD().has_permission(request, view))

    def test_others_no_permission(self):
        for user in [self.admin_user, self.timetable_head_user,
                     self.school_timetabler_user, self.dean_user,
                     self.lecturer_user, self.student_user]:
            request = Mock(user=user, data={'department_id': str(self.department.id)})
            view = Mock(kwargs={})
            self.assertFalse(IsHOD().has_permission(request, view))

    def test_object_permission_for_department(self):
        request = Mock(user=self.hod_user)
        view = Mock()
        self.assertTrue(IsHOD().has_object_permission(request, view, self.department))
        self.assertFalse(IsHOD().has_object_permission(request, view, self.department2))

    def test_object_permission_for_course(self):
        request = Mock(user=self.hod_user)
        view = Mock()
        self.assertTrue(IsHOD().has_object_permission(request, view, self.course))
        other_course = Course.objects.create(
            name='Other', code='OTH', department=self.department2,
            level='1', duration_years=3
        )
        self.assertFalse(IsHOD().has_object_permission(request, view, other_course))

    def test_object_permission_for_lecturer(self):
        request = Mock(user=self.hod_user)
        view = Mock()
        self.assertTrue(IsHOD().has_object_permission(request, view, self.lecturer))
        # Create another lecturer not in this department
        other_lecturer_user = User.objects.create_user(
            username='other_lect', email='other_lect@test.edu', password='pass',
            role='lecturer'
        )
        other_lecturer = Lecturer.objects.create(
            user=other_lecturer_user, title='Prof.', max_weekly_hours=20
        )
        LecturerDepartment.objects.create(
            lecturer=other_lecturer, department=self.department2, is_primary=True
        )
        self.assertFalse(IsHOD().has_object_permission(request, view, other_lecturer))

    def test_object_permission_for_student(self):
        request = Mock(user=self.hod_user)
        view = Mock()
        self.assertTrue(IsHOD().has_object_permission(request, view, self.student))
        # Student in other department
        other_course = Course.objects.create(
            name='Other', code='OTH2', department=self.department2,
            level='1', duration_years=3
        )
        other_student = Student.objects.create(
            user=self.other_user, registration_number='CS002',
            course=other_course, year_of_study=1, current_semester=1,
            enrollment_date='2024-01-01'
        )
        self.assertFalse(IsHOD().has_object_permission(request, view, other_student))


class TestIsDean(BasePermissionTestCase):
    def test_dean_has_permission(self):
        request = Mock(user=self.dean_user)
        self.assertTrue(IsDean().has_permission(request, None))

    def test_others_no_permission(self):
        for user in [self.admin_user, self.timetable_head_user,
                     self.school_timetabler_user, self.hod_user,
                     self.lecturer_user, self.student_user]:
            request = Mock(user=user)
            self.assertFalse(IsDean().has_permission(request, None))

    def test_object_permission_for_school(self):
        request = Mock(user=self.dean_user)
        view = Mock()
        self.assertTrue(IsDean().has_object_permission(request, view, self.school))
        other_school = School.objects.create(name='business', code='BUS')
        self.assertFalse(IsDean().has_object_permission(request, view, other_school))

    def test_object_permission_for_department(self):
        request = Mock(user=self.dean_user)
        view = Mock()
        self.assertTrue(IsDean().has_object_permission(request, view, self.department))
        self.assertTrue(IsDean().has_object_permission(request, view, self.department2))
        other_school = School.objects.create(name='business', code='BUS')
        other_dept = Department.objects.create(
            name='Other', code='OTH', school=other_school
        )
        self.assertFalse(IsDean().has_object_permission(request, view, other_dept))

    def test_object_permission_for_course(self):
        request = Mock(user=self.dean_user)
        view = Mock()
        self.assertTrue(IsDean().has_object_permission(request, view, self.course))
        # create course in other department of same school (should still be true)
        other_course = Course.objects.create(
            name='Other', code='OTH', department=self.department2,
            level='1', duration_years=3
        )
        self.assertTrue(IsDean().has_object_permission(request, view, other_course))

    def test_object_permission_for_venue(self):
        request = Mock(user=self.dean_user)
        view = Mock()
        self.assertTrue(IsDean().has_object_permission(request, view, self.venue))
        other_venue = Venue.objects.create(
            name='Other', code='OTH', school=self.school
        )
        self.assertTrue(IsDean().has_object_permission(request, view, other_venue))


class TestIsLecturer(BasePermissionTestCase):
    def test_lecturer_has_permission(self):
        request = Mock(user=self.lecturer_user)
        self.assertTrue(IsLecturer().has_permission(request, None))

    def test_others_no_permission(self):
        for user in [self.admin_user, self.timetable_head_user,
                     self.school_timetabler_user, self.hod_user,
                     self.dean_user, self.student_user]:
            request = Mock(user=user)
            self.assertFalse(IsLecturer().has_permission(request, None))

    def test_object_permission_for_timetable_slot(self):
        request = Mock(user=self.lecturer_user)
        view = Mock()
        self.assertTrue(IsLecturer().has_object_permission(request, view, self.slot))
        # Create a slot with different lecturer
        other_lecturer_user = User.objects.create_user(
            username='other_lect2', email='other_lect2@test.edu', password='pass',
            role='lecturer'
        )
        other_lecturer = Lecturer.objects.create(
            user=other_lecturer_user, title='Dr.', max_weekly_hours=20
        )
        other_slot = TimetableSlot.objects.create(
            timetable=self.timetable, unit=self.unit, lecturer=other_lecturer,
            venue=self.venue, day='tuesday', time_slot='11:00-13:00',
            week_number=1, topic='Other'
        )
        self.assertFalse(IsLecturer().has_object_permission(request, view, other_slot))

    def test_object_permission_for_lecturerunit(self):
        # Assume LecturerUnit object exists
        from ..models import LecturerUnit
        lu = LecturerUnit.objects.create(lecturer=self.lecturer, unit=self.unit)
        request = Mock(user=self.lecturer_user)
        view = Mock()
        self.assertTrue(IsLecturer().has_object_permission(request, view, lu))
        # other lecturer's unit
        other_lecturer_user = User.objects.create_user(
            username='other_lect3', email='other_lect3@test.edu', password='pass',
            role='lecturer'
        )
        other_lecturer = Lecturer.objects.create(
            user=other_lecturer_user, title='Dr.', max_weekly_hours=20
        )
        other_lu = LecturerUnit.objects.create(lecturer=other_lecturer, unit=self.unit)
        self.assertFalse(IsLecturer().has_object_permission(request, view, other_lu))


class TestIsStudent(BasePermissionTestCase):
    def test_student_has_permission(self):
        request = Mock(user=self.student_user)
        self.assertTrue(IsStudent().has_permission(request, None))

    def test_others_no_permission(self):
        for user in [self.admin_user, self.timetable_head_user,
                     self.school_timetabler_user, self.hod_user,
                     self.dean_user, self.lecturer_user]:
            request = Mock(user=user)
            self.assertFalse(IsStudent().has_permission(request, None))

    def test_object_permission_for_student_unit(self):
        from ..models import StudentUnit
        su = StudentUnit.objects.create(student=self.student, unit=self.unit)
        request = Mock(user=self.student_user)
        view = Mock()
        self.assertTrue(IsStudent().has_object_permission(request, view, su))
        # other student's unit
        other_su = StudentUnit.objects.create(student=Student.objects.get(user=self.other_user), unit=self.unit)
        self.assertFalse(IsStudent().has_object_permission(request, view, other_su))

    def test_object_permission_for_notification(self):
        from ..models import Notification
        from django.utils import timezone
        notif = Notification.objects.create(
            user=self.student_user, notification_type='test', channel='email',
            title='Test', message='test', priority='normal',
            scheduled_for=timezone.now()
        )
        request = Mock(user=self.student_user)
        view = Mock()
        self.assertTrue(IsStudent().has_object_permission(request, view, notif))
        other_notif = Notification.objects.create(
            user=self.other_user, notification_type='test', channel='email',
            title='Test', message='test', priority='normal',
            scheduled_for=timezone.now()
        )
        self.assertFalse(IsStudent().has_object_permission(request, view, other_notif))


class TestCompositePermissions(BasePermissionTestCase):
    def test_IsAdminOrHOD(self):
        perm = IsAdminOrHOD()
        request_admin = Mock(user=self.admin_user)
        request_hod = Mock(user=self.hod_user)
        request_other = Mock(user=self.lecturer_user)
        self.assertTrue(perm.has_permission(request_admin, None))
        self.assertTrue(perm.has_permission(request_hod, None))
        self.assertFalse(perm.has_permission(request_other, None))

        # Object permission
        self.assertTrue(perm.has_object_permission(request_admin, None, self.department))
        self.assertTrue(perm.has_object_permission(request_hod, None, self.department))
        self.assertFalse(perm.has_object_permission(request_hod, None, self.department2))

    def test_CanGenerateTimetable(self):
        perm = CanGenerateTimetable()
        users = [self.admin_user, self.timetable_head_user, self.school_timetabler_user]
        for user in users:
            request = Mock(user=user)
            self.assertTrue(perm.has_permission(request, None))
        # Others cannot
        for user in [self.hod_user, self.dean_user, self.lecturer_user, self.student_user]:
            request = Mock(user=user)
            self.assertFalse(perm.has_permission(request, None))

        # Object permission
        request = Mock(user=self.school_timetabler_user)
        self.assertTrue(perm.has_object_permission(request, None, self.timetable))
        other_school = School.objects.create(name='business', code='BUS')
        other_timetable = Timetable.objects.create(
            name='Other', semester=1, academic_year='2024/2025',
            school=other_school, status='draft', generated_by=self.admin_user
        )
        self.assertFalse(perm.has_object_permission(request, None, other_timetable))

    def test_CanViewTimetable(self):
        perm = CanViewTimetable()
        # Admin can view any
        request_admin = Mock(user=self.admin_user)
        self.assertTrue(perm.has_object_permission(request_admin, None, self.timetable))

        # Dean can view school's timetable
        request_dean = Mock(user=self.dean_user)
        self.assertTrue(perm.has_object_permission(request_dean, None, self.timetable))
        other_school = School.objects.create(name='business', code='BUS')
        other_timetable = Timetable.objects.create(
            name='Other', semester=1, academic_year='2024/2025',
            school=other_school, status='draft', generated_by=self.admin_user
        )
        self.assertFalse(perm.has_object_permission(request_dean, None, other_timetable))

        # HOD can view department's timetable (slot exists)
        request_hod = Mock(user=self.hod_user)
        self.assertTrue(perm.has_object_permission(request_hod, None, self.timetable))
        # Lecturer can view if assigned
        request_lecturer = Mock(user=self.lecturer_user)
        self.assertTrue(perm.has_object_permission(request_lecturer, None, self.timetable))
        # Student can view (belongs to school)
        request_student = Mock(user=self.student_user)
        self.assertTrue(perm.has_object_permission(request_student, None, self.timetable))

    def test_CanSendNotifications(self):
        perm = CanSendNotifications()
        # Admin and Timetable Head can send system-wide
        request_admin = Mock(user=self.admin_user, data={'scope': 'system'})
        self.assertTrue(perm.has_permission(request_admin, None))
        request_tt_head = Mock(user=self.timetable_head_user, data={'scope': 'system'})
        self.assertTrue(perm.has_permission(request_tt_head, None))
        # Dean can send school-wide
        request_dean = Mock(user=self.dean_user, data={'scope': 'school'})
        self.assertTrue(perm.has_permission(request_dean, None))
        # HOD can send department
        request_hod = Mock(user=self.hod_user, data={'scope': 'department'})
        self.assertTrue(perm.has_permission(request_hod, None))
        # Lecturer can send course
        request_lecturer = Mock(user=self.lecturer_user, data={'scope': 'course'})
        self.assertTrue(perm.has_permission(request_lecturer, None))
        # Others cannot
        request_student = Mock(user=self.student_user, data={'scope': 'system'})
        self.assertFalse(perm.has_permission(request_student, None))

    def test_IsDepartmentHOD(self):
        perm = IsDepartmentHOD()
        request = Mock(user=self.hod_user)
        view = Mock(kwargs={'department_id': str(self.department.id)})
        self.assertTrue(perm.has_permission(request, view))
        view = Mock(kwargs={'department_id': str(self.department2.id)})
        self.assertFalse(perm.has_permission(request, view))

    def test_IsSchoolTimetablerForSchool(self):
        perm = IsSchoolTimetablerForSchool()
        request = Mock(user=self.school_timetabler_user)
        view = Mock(kwargs={'school_id': str(self.school.id)})
        self.assertTrue(perm.has_permission(request, view))
        view = Mock(kwargs={'school_id': '999'})
        self.assertFalse(perm.has_permission(request, view))

    def test_CanUploadMaterials(self):
        perm = CanUploadMaterials()
        # Admin can upload
        request_admin = Mock(user=self.admin_user, data={'unit_id': self.unit.id})
        self.assertTrue(perm.has_permission(request_admin, None))
        # Lecturer who teaches unit can upload
        request_lecturer = Mock(user=self.lecturer_user, data={'unit_id': self.unit.id})
        self.assertTrue(perm.has_permission(request_lecturer, None))
        # Lecturer not assigned cannot
        other_lecturer_user = User.objects.create_user(
            username='other_lect4', email='other_lect4@test.edu', password='pass',
            role='lecturer'
        )
        other_lecturer = Lecturer.objects.create(
            user=other_lecturer_user, title='Dr.', max_weekly_hours=20
        )
        request_other_lecturer = Mock(user=other_lecturer_user, data={'unit_id': self.unit.id})
        self.assertFalse(perm.has_permission(request_other_lecturer, None))

    def test_ReadOnly(self):
        perm = ReadOnly()
        safe_methods = ['GET', 'HEAD', 'OPTIONS']
        unsafe_methods = ['POST', 'PUT', 'PATCH', 'DELETE']
        for method in safe_methods:
            request = Mock(method=method)
            self.assertTrue(perm.has_permission(request, None))
        for method in unsafe_methods:
            request = Mock(method=method)
            self.assertFalse(perm.has_permission(request, None))

    def test_IsOwnerOrReadOnly(self):
        perm = IsOwnerOrReadOnly()
        # Object with 'user' attribute
        class Dummy:
            user = self.student_user
        obj = Dummy()

        # Read allowed for anyone
        request_read = Mock(method='GET', user=self.other_user)
        self.assertTrue(perm.has_object_permission(request_read, None, obj))

        # Write only for owner
        request_owner = Mock(method='PUT', user=self.student_user)
        self.assertTrue(perm.has_object_permission(request_owner, None, obj))
        request_other = Mock(method='PUT', user=self.other_user)
        self.assertFalse(perm.has_object_permission(request_other, None, obj))

    def test_IsAdminOrReadOnly(self):
        perm = IsAdminOrReadOnly()
        # Read allowed for anyone authenticated
        request_read = Mock(method='GET', user=self.student_user)
        self.assertTrue(perm.has_permission(request_read, None))
        # Write only for admin
        request_admin_write = Mock(method='POST', user=self.admin_user)
        self.assertTrue(perm.has_permission(request_admin_write, None))
        request_other_write = Mock(method='POST', user=self.hod_user)
        self.assertFalse(perm.has_permission(request_other_write, None))

    def test_IsAdminOrHODOrReadOnly(self):
        perm = IsAdminOrHODOrReadOnly()
        # Read allowed
        request_read = Mock(method='GET', user=self.student_user)
        self.assertTrue(perm.has_permission(request_read, None))
        # Write for admin or hod
        request_admin_write = Mock(method='POST', user=self.admin_user)
        self.assertTrue(perm.has_permission(request_admin_write, None))
        request_hod_write = Mock(method='POST', user=self.hod_user)
        self.assertTrue(perm.has_permission(request_hod_write, None))
        request_lecturer_write = Mock(method='POST', user=self.lecturer_user)
        self.assertFalse(perm.has_permission(request_lecturer_write, None))