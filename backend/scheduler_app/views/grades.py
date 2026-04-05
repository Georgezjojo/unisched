from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from ..models import Student, Grade, StudentUnit

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def student_grades(request):
    """Return grades for the logged‑in student."""
    if request.user.role != 'student':
        return Response({'error': 'Only students can access grades.'},
                        status=status.HTTP_403_FORBIDDEN)

    semester = request.query_params.get('semester')
    student = get_object_or_404(Student, user=request.user)

    grades = Grade.objects.filter(student_unit__student=student)
    if semester:
        grades = grades.filter(student_unit__unit__semester=semester)

    data = []
    for g in grades.select_related('student_unit__unit'):
        data.append({
            'unit_code': g.student_unit.unit.code,
            'unit_name': g.student_unit.unit.name,
            'cat1': str(g.cat1) if g.cat1 is not None else '',
            'cat2': str(g.cat2) if g.cat2 is not None else '',
            'exam': str(g.exam) if g.exam is not None else '',
            'total': str(g.total) if g.total is not None else '',
            'grade': g.grade or '',
            'credits': g.student_unit.unit.credit_hours,
        })
    return Response(data)