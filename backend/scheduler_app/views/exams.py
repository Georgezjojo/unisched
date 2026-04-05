from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from ..models import Student, Exam, StudentUnit

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def student_exams(request):
    """Return exam schedule for the logged‑in student."""
    if request.user.role != 'student':
        return Response({'error': 'Only students can view exams.'},
                        status=status.HTTP_403_FORBIDDEN)

    student = get_object_or_404(Student, user=request.user)
    enrolled_units = StudentUnit.objects.filter(student=student).values_list('unit_id', flat=True)
    exams = Exam.objects.filter(unit_id__in=enrolled_units).select_related('unit', 'venue')

    data = []
    for e in exams:
        data.append({
            'unit_code': e.unit.code,
            'unit_name': e.unit.name,
            'date': e.date.isoformat(),
            'time': f"{e.start_time.strftime('%I:%M %p')} - {e.end_time.strftime('%I:%M %p')}",
            'venue': e.venue.name if e.venue else 'TBA',
            'duration': f"{e.duration_minutes} min",
            'seat': e.seat_number or '',
        })
    return Response(data)