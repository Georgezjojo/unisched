from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from ..models import Student, Attendance, StudentUnit

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def student_attendance(request):
    """Return attendance records for the logged‑in student."""
    if request.user.role != 'student':
        return Response({'error': 'Only students can view attendance.'},
                        status=status.HTTP_403_FORBIDDEN)

    unit_id = request.query_params.get('unit')
    student = get_object_or_404(Student, user=request.user)

    records = Attendance.objects.filter(student_unit__student=student)
    if unit_id:
        records = records.filter(student_unit__unit_id=unit_id)

    data = []
    for r in records.select_related('student_unit__unit'):
        data.append({
            'date': r.date.isoformat(),
            'unit_code': r.student_unit.unit.code,
            'unit_name': r.student_unit.unit.name,
            'status': r.status,
            'remark': r.remark or '',
            'unit_id': r.student_unit.unit.unit_id,
        })
    return Response(data)