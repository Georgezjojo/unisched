from django.urls import path
from scheduler_app.views.schools import (
    SchoolListView,
    SchoolDetailView,
    DepartmentListView,
    DepartmentDetailView,
    DepartmentCoursesView,
    CourseListView,
    CourseDetailView,
    CourseUnitsView,
    UnitListView,
    UnitDetailView,
    UnitLecturersView,
    UnitStudentsView,
    SchoolEventListView,
    SchoolEventCreateView,
    SchoolEventDetailView,
)

urlpatterns = [
    # Schools
    path('', SchoolListView.as_view(), name='school_list'),
    path('<int:pk>/', SchoolDetailView.as_view(), name='school_detail'),

    # Departments
    path('departments/', DepartmentListView.as_view(), name='department_list'),
    path('departments/<int:pk>/', DepartmentDetailView.as_view(), name='department_detail'),
    path('departments/<int:pk>/courses/', DepartmentCoursesView.as_view(), name='department_courses'),

    # Courses
    path('courses/', CourseListView.as_view(), name='course_list'),
    path('courses/<int:pk>/', CourseDetailView.as_view(), name='course_detail'),
    path('courses/<int:pk>/units/', CourseUnitsView.as_view(), name='course_units'),          # authenticated

    # Units
    path('units/', UnitListView.as_view(), name='unit_list'),
    path('units/<int:pk>/', UnitDetailView.as_view(), name='unit_detail'),
    path('units/<int:pk>/lecturers/', UnitLecturersView.as_view(), name='unit_lecturers'),
    path('units/<int:pk>/students/', UnitStudentsView.as_view(), name='unit_students'),

    # School events
    path('events/', SchoolEventListView.as_view(), name='school_event_list'),
    path('events/create/', SchoolEventCreateView.as_view(), name='school_event_create'),
    path('events/<int:pk>/', SchoolEventDetailView.as_view(), name='school_event_detail'),
]