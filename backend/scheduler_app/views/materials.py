from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from ..models import Material, Unit, Lecturer
from django.shortcuts import get_object_or_404

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def materials_list(request):
    """Return a list of materials. Optionally filtered by unit."""
    unit_id = request.query_params.get('unit')

    # For students, only show materials from units they are enrolled in
    if request.user.role == 'student':
        from ..models import Student, StudentUnit
        student = get_object_or_404(Student, user=request.user)
        enrolled_units = StudentUnit.objects.filter(student=student).values_list('unit_id', flat=True)
        queryset = Material.objects.filter(unit_id__in=enrolled_units, is_active=True)
    else:
        queryset = Material.objects.filter(is_active=True)

    if unit_id:
        queryset = queryset.filter(unit_id=unit_id)

    # Optionally filter by lecturer (if the user is a lecturer, show their own materials)
    if request.user.role == 'lecturer':
        lecturer = get_object_or_404(Lecturer, user=request.user)
        queryset = queryset.filter(lecturer=lecturer)

    data = []
    for m in queryset.select_related('unit', 'lecturer__user'):
        data.append({
            'id': m.material_id,
            'title': m.title,
            'type': m.material_type,
            'description': m.description,
            'file_url': m.file_url,
            'unit_id': m.unit.unit_id,
            'unit_code': m.unit.code,
        })
    return Response(data)