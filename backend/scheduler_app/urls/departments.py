from django.urls import path
from scheduler_app.views.departments import DepartmentListView, DepartmentDetailView

urlpatterns = [
    path('', DepartmentListView.as_view(), name='department-list'),
    path('<int:id>/', DepartmentDetailView.as_view(), name='department-detail'),
]