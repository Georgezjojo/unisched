from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from ..models import Department, Lecturer, School


@login_required
def admin_dashboard(request):
    """Render admin dashboard."""
    if request.user.role not in ['admin', 'timetable_head']:
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard')
    return render(request, 'dashboard_admin.html')


@login_required
def dean_dashboard(request):
    """Render dean dashboard."""
    if request.user.role != 'dean':
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard')

    # Get the school where this user is dean
    try:
        school = School.objects.get(dean=request.user)
        context = {'school': school}
    except School.DoesNotExist:
        messages.warning(request, 'No school found for your dean account.')
        context = {'school': None}

    return render(request, 'dashboard_dean.html', context)


@login_required
def hod_dashboard(request):
    """Render HOD dashboard."""
    if request.user.role != 'hod':
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard')

    # Get the department where this user is HOD
    try:
        department = Department.objects.get(hod=request.user)
        context = {'department': department}
    except Department.DoesNotExist:
        messages.warning(request, 'No department found for your HOD account.')
        context = {'department': None}

    return render(request, 'dashboard_hod.html', context)


@login_required
def lecturer_dashboard(request):
    """Render lecturer dashboard."""
    if request.user.role != 'lecturer':
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard')

    # Get lecturer profile to pass department or other info
    try:
        lecturer = Lecturer.objects.get(user=request.user)
        context = {'lecturer': lecturer}
    except Lecturer.DoesNotExist:
        context = {}

    return render(request, 'dashboard_lecturer.html', context)


@login_required
def student_dashboard(request):
    """Render student dashboard."""
    if request.user.role != 'student':
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard')
    return render(request, 'dashboard_student.html')


@login_required
def university_timetabler_dashboard(request):
    """Render university timetabler dashboard."""
    if request.user.role != 'university_timetabler':
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard')
    return render(request, 'dashboard_university_timetabler.html')


# General dashboard that redirects based on role
@login_required
def dashboard_redirect(request):
    """Redirect user to their role-specific dashboard."""
    role_dashboard_map = {
        'admin': 'admin_dashboard',
        'timetable_head': 'admin_dashboard',
        'dean': 'dean_dashboard',
        'hod': 'hod_dashboard',
        'lecturer': 'lecturer_dashboard',
        'student': 'student_dashboard',
        'university_timetabler': 'university_timetabler_dashboard',
    }
    url_name = role_dashboard_map.get(request.user.role)
    if url_name:
        return redirect(url_name)
    # Fallback to student dashboard if role not recognized
    return redirect('student_dashboard')