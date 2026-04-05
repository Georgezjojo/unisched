from rest_framework import status
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from django.contrib.auth import authenticate, get_user_model, update_session_auth_hash, login, logout as django_logout
from rest_framework_simplejwt.tokens import RefreshToken
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
import json
import os
import logging
import random
from ..models import (
    Student, Course, Lecturer, Department, NotificationPreference,
    Unit, StudentUnit, StudentGroup, LecturerDepartment, School
)
from ..serializers import UserUpdateSerializer

# Set up logger
logger = logging.getLogger(__name__)

User = get_user_model()

# -------------------- LOGIN --------------------
@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def login_view(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return Response(
                {'error': 'Please provide both email and password'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = authenticate(request, username=email, password=password)
        
        if user is not None:
            if not user.is_active:
                return Response(
                    {'error': 'Account is disabled. Contact administrator.'},
                    status=status.HTTP_401_UNAUTHORIZED
                )
            
            # Create session for HTML views (required for dashboard, etc.)
            login(request._request, user)
            
            refresh = RefreshToken.for_user(user)
            
            role = user.role if hasattr(user, 'role') and user.role else 'student'
            
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': {
                    'id': user.id,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'role': role
                }
            }, status=status.HTTP_200_OK)
        else:
            return Response(
                {'error': 'Invalid credentials'},
                status=status.HTTP_401_UNAUTHORIZED
            )
            
    except json.JSONDecodeError:
        return Response(
            {'error': 'Invalid JSON format'},
            status=status.HTTP_400_BAD_REQUEST
        )
    except Exception as e:
        return Response(
            {'error': str(e)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

# -------------------- REGISTER --------------------
@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def register_view(request):
    try:
        data = request.data
        email = data.get('email')
        password = data.get('password')
        first_name = data.get('first_name', '')
        last_name = data.get('last_name', '')
        role = data.get('role', 'student').lower()

        if not email or not password:
            return Response(
                {'success': False, 'error': 'Email and password are required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(email=email).exists():
            return Response(
                {'success': False, 'error': 'A user with this email already exists'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Student-specific validations
        if role == 'student':
            admission_number = data.get('admission_number', '').strip()
            course_id = data.get('course_id')
            year_of_study = data.get('year_of_study')

            if not admission_number:
                return Response(
                    {'success': False, 'error': 'Admission number is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if Student.objects.filter(registration_number=admission_number).exists():
                return Response(
                    {'success': False, 'error': 'This admission number is already registered'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if not course_id:
                return Response(
                    {'success': False, 'error': 'Course selection is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                course = Course.objects.get(pk=int(course_id))
            except (ValueError, Course.DoesNotExist):
                return Response(
                    {'success': False, 'error': 'Selected course does not exist or invalid ID'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                year_int = int(year_of_study)
                if year_int not in [1,2,3,4,5,6]:
                    return Response(
                        {'success': False, 'error': 'Year of study must be between 1 and 6'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            except (TypeError, ValueError):
                return Response(
                    {'success': False, 'error': 'Year of study must be a number'},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Staff roles that require a school (and optionally department)
        elif role in ['lecturer', 'hod', 'dean', 'school_timetabler', 'university_timetabler']:
            school_id = data.get('school_id')
            if not school_id:
                return Response(
                    {'success': False, 'error': 'School selection is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            try:
                school = School.objects.get(pk=int(school_id))
            except (ValueError, School.DoesNotExist):
                return Response(
                    {'success': False, 'error': 'Selected school does not exist'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # For roles that require a department (all except dean and university_timetabler)
            if role in ['lecturer', 'hod', 'school_timetabler']:
                department_id = data.get('department_id')
                if not department_id:
                    return Response(
                        {'success': False, 'error': 'Department selection is required for lecturers, HODs, and school timetablers'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                try:
                    department = Department.objects.get(pk=int(department_id), school=school)
                except (ValueError, Department.DoesNotExist):
                    return Response(
                        {'success': False, 'error': 'Selected department does not exist in the chosen school'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

        # Create user
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            is_active=True
        )

        if hasattr(user, 'role'):
            user.role = role
            user.save()

        # Role-specific profile creation
        if role == 'student':
            student = Student.objects.create(
                user=user,
                registration_number=admission_number,
                course=course,
                year_of_study=year_int,
                current_semester=1,
                enrollment_date=timezone.now().date()
            )

            # Auto-enroll in core units
            core_units = Unit.objects.filter(
                course=course,
                year_of_study=year_int,
                unit_type='core'
            )
            enrolled_count = 0
            for unit in core_units:
                _, created = StudentUnit.objects.get_or_create(student=student, unit=unit)
                if created:
                    enrolled_count += 1
            if enrolled_count:
                logger.info(f"Auto-enrolled student {user.email} in {enrolled_count} core units")

            # Assign to a random group
            possible_groups = StudentGroup.objects.filter(
                course=course,
                year_of_study=year_int
            )
            if possible_groups.exists():
                group = random.choice(list(possible_groups))
                student.group = group
                student.save()
                logger.info(f"Assigned student {user.email} to group {group.name}")
            else:
                logger.warning(f"No groups found for {course.code} year {year_int}")

        elif role == 'lecturer':
            # Create lecturer with primary department
            lecturer = Lecturer.objects.create(
                user=user,
                title=data.get('title', ''),
                staff_id=data.get('staff_id', ''),
                specialization=data.get('specialization', ''),
                max_weekly_hours=data.get('max_weekly_hours', 20),
                office_location=data.get('office_location', '')
            )
            # Add department assignment as primary
            LecturerDepartment.objects.create(
                lecturer=lecturer,
                department=department,
                is_primary=True
            )
            logger.info(f"Created lecturer {user.email} with primary department {department.name}")

        elif role == 'hod':
            # Create lecturer (HODs are also lecturers) with primary department
            lecturer = Lecturer.objects.create(
                user=user,
                title=data.get('title', ''),
                staff_id=data.get('staff_id', ''),
                specialization=data.get('specialization', ''),
                max_weekly_hours=data.get('max_weekly_hours', 20),
                office_location=data.get('office_location', '')
            )
            LecturerDepartment.objects.create(
                lecturer=lecturer,
                department=department,
                is_primary=True
            )
            # Also set the department's hod field
            department.hod = user
            department.save()
            logger.info(f"Created HOD {user.email} for department {department.name}")

        elif role == 'dean':
            # Dean does not have a separate profile model; just set the School.dean field
            school.dean = user
            school.save()
            logger.info(f"Set {user.email} as dean of school {school.name}")

        elif role == 'school_timetabler':
            # No separate profile model; just set the department's timetabler field
            department.timetabler = user
            department.save()
            logger.info(f"Set {user.email} as school timetabler for department {department.name}")

        elif role == 'university_timetabler':
            # No extra profile needed – just the user with this role
            logger.info(f"Created university timetabler {user.email}")

        # Create notification preferences
        NotificationPreference.objects.get_or_create(user=user)

        # Send welcome email
        try:
            full_name = f"{first_name} {last_name}".strip()
            subject = "Welcome to University Timetable System"
            message = f"""Dear {full_name if full_name else email},

Welcome to the University of Embu Timetable System.
Your account has been created successfully.

Role: {role.capitalize()}
Username: {email}

Please login to access the system.

Best regards,
University Timetable Team"""
            from_email = settings.DEFAULT_FROM_EMAIL
            recipient_list = [email]

            send_mail(subject, message, from_email, recipient_list, fail_silently=False)
            logger.info(f"Welcome email sent to {email}")
        except Exception as e:
            logger.error(f"Failed to send welcome email to {email}: {str(e)}")

        return Response({
            'success': True,
            'message': 'Registration successful! Please log in.',
            'user_id': user.id
        }, status=status.HTTP_201_CREATED)

    except Exception as e:
        return Response(
            {'success': False, 'error': str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )

# -------------------- PROFILE (GET) --------------------
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def profile_view(request):
    """Return detailed profile of the currently authenticated user."""
    user = request.user
    data = {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'phone_number': user.phone_number,
        'role': user.role,
        'profile_picture': user.profile_picture.url if user.profile_picture else None,
        'date_joined': user.date_joined,
        'last_login': user.last_login,
        'is_verified': user.is_verified,
    }

    if user.role == 'student':
        try:
            # Use select_related to fetch course and group in one query
            student = Student.objects.select_related('course', 'group').get(user=user)
            data['admission_number'] = student.registration_number
            data['course'] = {
                'id': student.course.id,
                'name': student.course.name,
                'code': student.course.code,
            }
            data['year_of_study'] = student.year_of_study
            data['current_semester'] = student.current_semester
            data['enrollment_date'] = student.enrollment_date
            data['group'] = student.group.name if student.group else None
        except Student.DoesNotExist:
            data['admission_number'] = None

    elif user.role == 'lecturer':
        try:
            lecturer = Lecturer.objects.select_related('user').get(user=user)
            data['title'] = lecturer.title
            # Get primary department efficiently
            try:
                primary_assignment = lecturer.department_assignments.select_related('department').get(is_primary=True)
                primary_dept = primary_assignment.department
                data['department'] = {
                    'id': primary_dept.id,
                    'name': primary_dept.name,
                    'code': primary_dept.code,
                }
            except LecturerDepartment.DoesNotExist:
                data['department'] = None

            # All departments (prefetch to reduce queries)
            dept_assignments = lecturer.department_assignments.select_related('department').all()
            data['departments'] = [
                {
                    'id': da.department.id,
                    'name': da.department.name,
                    'is_primary': da.is_primary
                }
                for da in dept_assignments
            ]
            data['specialization'] = lecturer.specialization
        except Lecturer.DoesNotExist:
            pass

    elif user.role == 'hod':
        try:
            hod_department = Department.objects.select_related('school').get(hod=user)
            data['department'] = {
                'id': hod_department.id,
                'name': hod_department.name,
                'school': hod_department.school.name,
            }
        except Department.DoesNotExist:
            pass

    elif user.role == 'dean':
        try:
            school = School.objects.get(dean=user)
            data['school'] = {
                'id': school.id,
                'name': school.name,
                'code': school.code,
            }
        except School.DoesNotExist:
            data['school'] = None

    elif user.role == 'school_timetabler':
        # Find the department where this user is timetabler
        try:
            timetabler_department = Department.objects.get(timetabler=user)
            data['department'] = {
                'id': timetabler_department.id,
                'name': timetabler_department.name,
                'school': timetabler_department.school.name,
            }
            data['school'] = {
                'id': timetabler_department.school.id,
                'name': timetabler_department.school.name,
                'code': timetabler_department.school.code,
            }
        except Department.DoesNotExist:
            data['department'] = None
            data['school'] = None

    elif user.role == 'university_timetabler':
        # For university timetabler, we don't have a dedicated profile model, but we could return the school if needed.
        # Optionally, we might store a relation; for now, just return an empty school.
        data['school'] = None

    response = Response(data)
    response['Cache-Control'] = 'private, max-age=60'
    return response

# -------------------- UPDATE PROFILE --------------------
@api_view(['PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@csrf_exempt
def update_profile_view(request):
    """Update user profile, including profile picture."""
    user = request.user
    remove_picture = request.data.get('remove_picture') == 'true'
    if remove_picture and user.profile_picture:
        if os.path.isfile(user.profile_picture.path):
            os.remove(user.profile_picture.path)
        user.profile_picture = None
        user.save()
        mutable_data = request.data.copy()
        mutable_data.pop('remove_picture', None)
    else:
        mutable_data = request.data

    serializer = UserUpdateSerializer(user, data=mutable_data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response({
            'success': True,
            'message': 'Profile updated successfully',
            'data': serializer.data
        }, status=status.HTTP_200_OK)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# -------------------- CHANGE PASSWORD --------------------
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def change_password_view(request):
    """Change the authenticated user's password."""
    user = request.user
    old_password = request.data.get('old_password')
    new_password = request.data.get('new_password')

    if not old_password or not new_password:
        return Response(
            {'error': 'Both old and new password are required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not user.check_password(old_password):
        return Response(
            {'error': 'Old password is incorrect'},
            status=status.HTTP_400_BAD_REQUEST
        )

    from django.contrib.auth.password_validation import validate_password
    try:
        validate_password(new_password, user)
    except Exception as e:
        return Response(
            {'error': list(e.messages) if hasattr(e, 'messages') else str(e)},
            status=status.HTTP_400_BAD_REQUEST
        )

    user.set_password(new_password)
    user.save()
    update_session_auth_hash(request, user)

    return Response({
        'success': True,
        'message': 'Password changed successfully'
    }, status=status.HTTP_200_OK)

# -------------------- LOGOUT (token blacklist + session clear) --------------------
@api_view(['POST'])
@permission_classes([IsAuthenticated])
@csrf_exempt
def logout_view(request):
    """Blacklist the refresh token and clear Django session."""
    try:
        refresh_token = request.data.get('refresh')
        if refresh_token:
            token = RefreshToken(refresh_token)
            token.blacklist()
    except Exception as e:
        logger.warning(f"Failed to blacklist token: {e}")
        # Continue even if token blacklist fails – we still want to clear session

    # Clear Django session
    django_logout(request._request)

    return Response({'success': True, 'message': 'Logged out successfully'})