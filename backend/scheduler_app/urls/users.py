# backend/scheduler_app/urls/users.py
from django.urls import path
from scheduler_app.views.auth_views import (
    profile_view,
    update_profile_view,
    change_password_view,
)
from scheduler_app.views.users import (
    UserListView,
    UserDetailView,
    UserCreateView,
    UserUpdateView,
    UserDeleteView,
    StudentListView,
    StudentDetailView,
    StudentRegisterView,
    LecturerListView,
    LecturerDetailView,
    LecturerRegisterView,
    DepartmentHODView,
    DepartmentLecturersView,
    UserProfileView,  # NEW: handles GET and PATCH at /api/users/profile/
)

urlpatterns = [
    # Profile endpoints - single view for GET and PATCH (supports frontend)
    path('profile/', UserProfileView.as_view(), name='profile'),
    path('change-password/', change_password_view, name='change_password'),

    # User management (admin only)
    path('', UserListView.as_view(), name='user_list'),
    path('create/', UserCreateView.as_view(), name='user_create'),
    path('<int:pk>/', UserDetailView.as_view(), name='user_detail'),
    path('<int:pk>/update/', UserUpdateView.as_view(), name='user_update'),
    path('<int:pk>/delete/', UserDeleteView.as_view(), name='user_delete'),

    # Student endpoints
    path('students/', StudentListView.as_view(), name='student_list'),
    path('students/<int:pk>/', StudentDetailView.as_view(), name='student_detail'),
    path('students/register/', StudentRegisterView.as_view(), name='student_register'),

    # Lecturer endpoints
    path('lecturers/', LecturerListView.as_view(), name='lecturer_list'),
    path('lecturers/<int:pk>/', LecturerDetailView.as_view(), name='lecturer_detail'),
    path('lecturers/register/', LecturerRegisterView.as_view(), name='lecturer_register'),

    # Department HOD endpoints
    path('department-hod/', DepartmentHODView.as_view(), name='department_hod'),
    path('department-lecturers/', DepartmentLecturersView.as_view(), name='department_lecturers'),
]