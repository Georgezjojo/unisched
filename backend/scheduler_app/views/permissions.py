# backend/scheduler_app/views/permissions.py
"""
Custom permission classes for the University Timetable System.
Based on the 6 user roles defined in the system (plus dean and university_timetabler).
"""
from rest_framework import permissions
from ..models import (
    Department, School, Course, Lecturer, Student,
    LecturerUnit, TimetableSlot, Timetable
)


class IsAdmin(permissions.BasePermission):
    """
    Permission check for System Administrator.
    System Administrator has full system control.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'admin'
    
    def has_object_permission(self, request, view, obj):
        return request.user.is_authenticated and request.user.role == 'admin'


class IsUniversityTimetabler(permissions.BasePermission):
    """
    Permission check for University Timetabler.
    Has global access to all schools and timetables.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'university_timetabler'
    
    def has_object_permission(self, request, view, obj):
        # University timetabler has full access to all objects
        return request.user.is_authenticated and request.user.role == 'university_timetabler'


class IsHOD(permissions.BasePermission):
    """
    Permission check for Head of Department (HOD).
    Manages department-level data and approvals.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated or request.user.role != 'hod':
            return False
        
        # Get the department where this user is HOD
        department = Department.objects.filter(hod=request.user).first()
        if not department:
            return False
        
        # Check if view is department-specific
        dept_id = view.kwargs.get('department_id') or request.data.get('department_id')
        if dept_id:
            return str(department.id) == str(dept_id)
        
        return True
    
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated or request.user.role != 'hod':
            return False
        
        department = Department.objects.filter(hod=request.user).first()
        if not department:
            return False
        hod_department = department
        
        # Check different object types
        if isinstance(obj, Department):
            return obj == hod_department
        elif hasattr(obj, 'department'):
            return obj.department == hod_department
        elif hasattr(obj, 'course'):
            return obj.course.department == hod_department
        elif hasattr(obj, 'lecturer'):
            # obj.lecturer is a Lecturer instance; check if any of its departments is hod_department
            return hod_department in obj.lecturer.departments.all()
        elif hasattr(obj, 'student'):
            return obj.student.course.department == hod_department
        
        return False


class IsDean(permissions.BasePermission):
    """
    Permission check for Dean.
    Oversees an entire school.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'dean'
    
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated or request.user.role != 'dean':
            return False
        
        # Get the school where this user is dean
        school = request.user.dean_of.first()
        if not school:
            return False
        
        # Check different object types
        if hasattr(obj, 'school'):
            return obj.school == school
        elif hasattr(obj, 'department'):
            return obj.department.school == school
        elif hasattr(obj, 'course'):
            return obj.course.department.school == school
        elif hasattr(obj, 'venue'):
            return obj.venue.school == school
        
        return False


class IsLecturer(permissions.BasePermission):
    """
    Permission check for Lecturer.
    Manages teaching schedule and materials.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'lecturer'
    
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated or request.user.role != 'lecturer':
            return False
        
        try:
            lecturer = Lecturer.objects.get(user=request.user)
        except Lecturer.DoesNotExist:
            return False
        
        # Check different object types
        if hasattr(obj, 'lecturer'):
            return obj.lecturer == lecturer
        elif hasattr(obj, 'timetable_slot') and hasattr(obj.timetable_slot, 'lecturer'):
            return obj.timetable_slot.lecturer == lecturer
        elif isinstance(obj, TimetableSlot):
            return obj.lecturer == lecturer
        elif hasattr(obj, 'unit'):
            # Check if lecturer is assigned to this unit via LecturerUnit
            return LecturerUnit.objects.filter(lecturer=lecturer, unit=obj.unit).exists()
        
        return False


class IsStudent(permissions.BasePermission):
    """
    Permission check for Student.
    Views timetable and receives notifications.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'student'
    
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated or request.user.role != 'student':
            return False
        
        try:
            student = Student.objects.get(user=request.user)
        except Student.DoesNotExist:
            return False
        
        # Check different object types
        if hasattr(obj, 'student'):
            return obj.student == student
        # Uncomment when Attendance and Grade models are implemented
        # elif hasattr(obj, 'attendance_record'):
        #     return obj.attendance_record.student == student
        # elif hasattr(obj, 'grade'):
        #     return obj.grade.student == student
        elif hasattr(obj, 'notification'):
            return obj.notification.user == request.user
        elif hasattr(obj, 'user'):
            return obj.user == request.user
        
        return False


class IsAdminOrHOD(permissions.BasePermission):
    """
    Permission check for Admin or HOD.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.role == 'admin' or request.user.role == 'hod'
        )
    
    def has_object_permission(self, request, view, obj):
        if request.user.role == 'admin':
            return True
        
        if request.user.role == 'hod':
            department = Department.objects.filter(hod=request.user).first()
            if not department:
                return False
            hod_department = department
            
            # Check different object types
            if isinstance(obj, Department):
                return obj == hod_department
            elif hasattr(obj, 'department'):
                return obj.department == hod_department
            elif hasattr(obj, 'course'):
                return obj.course.department == hod_department
            elif hasattr(obj, 'lecturer'):
                return hod_department in obj.lecturer.departments.all()
        
        return False


class IsAdminOrHODOrSelf(permissions.BasePermission):
    """
    Permission check for Admin, HOD, or the user themselves.
    """
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        
        # Admin can do anything
        if request.user.role == 'admin':
            return True
        
        # HOD can access objects in their department
        if request.user.role == 'hod':
            department = Department.objects.filter(hod=request.user).first()
            if department:
                hod_department = department
                
                # Check if object belongs to HOD's department
                if hasattr(obj, 'department'):
                    return obj.department == hod_department
                elif hasattr(obj, 'course'):
                    return obj.course.department == hod_department
                elif hasattr(obj, 'lecturer'):
                    return hod_department in obj.lecturer.departments.all()
                elif hasattr(obj, 'student'):
                    return obj.student.course.department == hod_department
        
        # Check if it's the user's own object
        if hasattr(obj, 'user'):
            return obj.user == request.user
        elif hasattr(obj, 'student'):
            return obj.student.user == request.user
        elif hasattr(obj, 'lecturer'):
            return obj.lecturer.user == request.user
        
        return False


class CanGenerateTimetable(permissions.BasePermission):
    """
    Permission check for users who can generate timetables.
    Admin, University Timetabler, HOD, and Dean can generate timetables.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Allowed roles
        if request.user.role in ['admin', 'university_timetabler', 'hod', 'dean']:
            return True
        
        return False
    
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        
        # Admin and University Timetabler can generate for any timetable
        if request.user.role in ['admin', 'university_timetabler']:
            return True
        
        # HOD can generate for their department
        if request.user.role == 'hod':
            hod_department = Department.objects.filter(hod=request.user).first()
            if not hod_department:
                return False
            # Check if timetable belongs to HOD's department (or related)
            if hasattr(obj, 'department'):
                return obj.department == hod_department
            elif hasattr(obj, 'course'):
                return obj.course.department == hod_department
            elif hasattr(obj, 'slots'):
                # Check if any slot's unit belongs to HOD's department
                return obj.slots.filter(unit__course__department=hod_department).exists()
            return False
        
        # Dean can generate for their school
        if request.user.role == 'dean':
            school = request.user.dean_of.first()
            if not school:
                return False
            if hasattr(obj, 'school'):
                return obj.school == school
            elif hasattr(obj, 'department'):
                return obj.department.school == school
            return False
        
        return False


class CanViewTimetable(permissions.BasePermission):
    """
    Permission check for users who can view timetables.
    All authenticated users can view timetables, but with different scopes.
    """
    def has_permission(self, request, view):
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        
        # Admin and University Timetabler can view all
        if request.user.role in ['admin', 'university_timetabler']:
            return True
        
        # Dean can view their school's timetables
        if request.user.role == 'dean':
            school = request.user.dean_of.first()
            if school and hasattr(obj, 'school'):
                return obj.school == school
            return False
        
        # HOD can view their department's timetables
        if request.user.role == 'hod':
            hod_department = Department.objects.filter(hod=request.user).first()
            if hod_department:
                # For Timetable, we need to check if any slot belongs to HOD's department
                if isinstance(obj, Timetable):
                    return obj.slots.filter(unit__course__department=hod_department).exists()
                elif hasattr(obj, 'department'):
                    return obj.department == hod_department
        
        # Lecturer can view timetables they're assigned to
        if request.user.role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=request.user)
                if hasattr(obj, 'slots'):  # related name is 'slots'
                    # Check if any slot is assigned to this lecturer
                    return obj.slots.filter(lecturer=lecturer).exists()
                elif isinstance(obj, TimetableSlot):
                    return obj.lecturer == lecturer
            except Lecturer.DoesNotExist:
                pass
        
        # Student can view their own timetable (simplified: allow if timetable belongs to student's school)
        if request.user.role == 'student':
            try:
                student = Student.objects.get(user=request.user)
                if hasattr(obj, 'school'):
                    return obj.school == student.course.department.school
            except Student.DoesNotExist:
                pass
        
        return False


class CanSendNotifications(permissions.BasePermission):
    """
    Permission check for users who can send notifications.
    Admin can send system-wide notifications.
    University Timetabler and Dean can send school-wide notifications.
    HOD can send department notifications.
    Lecturer can send course notifications.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Check notification scope
        notification_scope = request.data.get('scope', 'system')
        
        if notification_scope == 'system':
            return request.user.role == 'admin'
        elif notification_scope == 'school':
            return request.user.role in ['admin', 'dean', 'university_timetabler']
        elif notification_scope == 'department':
            return request.user.role in ['admin', 'hod']
        elif notification_scope == 'course':
            return request.user.role in ['admin', 'hod', 'lecturer']
        
        return False


class IsDepartmentHOD(permissions.BasePermission):
    """
    Permission check if user is HOD of a specific department.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated or request.user.role != 'hod':
            return False
        
        department_id = view.kwargs.get('department_id') or request.data.get('department_id')
        if department_id:
            try:
                department = Department.objects.get(id=department_id)
                hod_dept = Department.objects.filter(hod=request.user).first()
                return hod_dept == department if hod_dept else False
            except Department.DoesNotExist:
                return False
        
        return True


class CanUploadMaterials(permissions.BasePermission):
    """
    Permission check for users who can upload course materials.
    Lecturers can upload for their units, HOD for department.
    """
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        
        # Admin can upload anywhere
        if request.user.role == 'admin':
            return True
        
        unit_id = request.data.get('unit_id')
        if unit_id:
            # Check if lecturer teaches this unit
            if request.user.role == 'lecturer':
                try:
                    lecturer = Lecturer.objects.get(user=request.user)
                    return LecturerUnit.objects.filter(lecturer=lecturer, unit_id=unit_id).exists()
                except Lecturer.DoesNotExist:
                    pass
        
        return False


class ReadOnly(permissions.BasePermission):
    """
    Permission check for read-only access.
    """
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS
    
    def has_object_permission(self, request, view, obj):
        return request.method in permissions.SAFE_METHODS


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Object-level permission to only allow owners of an object to edit it.
    Assumes the model instance has an `owner` attribute.
    """
    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any request
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions are only allowed to the owner
        if hasattr(obj, 'user'):
            return obj.user == request.user
        elif hasattr(obj, 'owner'):
            return obj.owner == request.user
        elif hasattr(obj, 'created_by'):
            return obj.created_by == request.user
        
        return False


class IsAdminOrReadOnly(permissions.BasePermission):
    """
    Permission check for Admin or read-only access.
    """
    def has_permission(self, request, view):
        # Read permissions are allowed to any request
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions are only allowed to admin
        return request.user.is_authenticated and request.user.role == 'admin'


class IsAdminOrHODOrReadOnly(permissions.BasePermission):
    """
    Permission check for Admin, HOD, or read-only access.
    """
    def has_permission(self, request, view):
        # Read permissions are allowed to any request
        if request.method in permissions.SAFE_METHODS:
            return True
        
        # Write permissions are allowed to admin or HOD
        return request.user.is_authenticated and request.user.role in ['admin', 'hod']


# Helper function to get permission classes based on role
def get_permission_classes_for_role(role, action=None):
    """
    Get appropriate permission classes based on user role and action.
    
    Args:
        role (str): User role ('admin', 'university_timetabler', 'hod', 'dean', 'lecturer', 'student')
        action (str, optional): Action being performed ('create', 'read', 'update', 'delete')
    
    Returns:
        list: List of permission classes
    """
    permission_map = {
        'admin': {
            'default': [IsAdmin],
            'read': [IsAdmin | ReadOnly],
            'write': [IsAdmin],
        },
        'university_timetabler': {
            'default': [IsUniversityTimetabler],
            'read': [IsUniversityTimetabler | ReadOnly],
            'write': [IsUniversityTimetabler],
        },
        'hod': {
            'default': [IsHOD],
            'read': [IsHOD | ReadOnly],
            'write': [IsHOD],
        },
        'dean': {
            'default': [IsDean],
            'read': [IsDean | ReadOnly],
            'write': [IsDean],
        },
        'lecturer': {
            'default': [IsLecturer],
            'read': [IsLecturer | ReadOnly],
            'write': [IsLecturer],
        },
        'student': {
            'default': [IsStudent],
            'read': [IsStudent | ReadOnly],
            'write': [IsStudent],
        },
    }
    
    if role not in permission_map:
        return [permissions.IsAuthenticated]
    
    if action and action in permission_map[role]:
        return permission_map[role][action]
    
    return permission_map[role]['default']


# Export all permission classes
__all__ = [
    'IsAdmin',
    'IsUniversityTimetabler',
    'IsHOD',
    'IsDean',
    'IsLecturer',
    'IsStudent',
    'IsAdminOrHOD',
    'IsAdminOrHODOrSelf',
    'CanGenerateTimetable',
    'CanViewTimetable',
    'CanSendNotifications',
    'IsDepartmentHOD',
    'CanUploadMaterials',
    'ReadOnly',
    'IsOwnerOrReadOnly',
    'IsAdminOrReadOnly',
    'IsAdminOrHODOrReadOnly',
    'get_permission_classes_for_role',
]