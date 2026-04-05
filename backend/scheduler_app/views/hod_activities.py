from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from ..models import SystemLog, Department, Lecturer, Student, LecturerDepartment
from ..serializers import SystemLogSerializer
from ..views.permissions import IsHOD

class HODActivitiesView(APIView):
    """
    Returns recent system activities for the HOD's department.
    """
    permission_classes = [IsAuthenticated, IsHOD]

    def get(self, request):
        # Get the HOD's department
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response({'detail': 'No department assigned to this HOD'}, status=404)

        # Optional: validate department query parameter
        dept_param = request.query_params.get('department')
        if dept_param and int(dept_param) != department.id:
            return Response({'detail': 'Department ID does not match your assigned department'}, status=403)

        # Collect user IDs associated with this department
        user_ids = set()
        user_ids.add(request.user.id)

        # Lecturers in this department
        lecturer_users = Lecturer.objects.filter(
            department_assignments__department=department
        ).values_list('user_id', flat=True)
        user_ids.update(lecturer_users)

        # Students in courses of this department
        student_users = Student.objects.filter(
            course__department=department
        ).values_list('user_id', flat=True)
        user_ids.update(student_users)

        # Get logs for these users, ordered by most recent
        logs = SystemLog.objects.filter(
            user_id__in=user_ids
        ).select_related('user').order_by('-created_at')[:20]

        serializer = SystemLogSerializer(logs, many=True)
        return Response(serializer.data)