from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db.models import Q
from ..models import Notice

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def notices_list(request):
    """Return a list of active notices/announcements."""
    now = timezone.now()
    # Active notices: is_active=True AND (no expiry OR expiry not passed)
    notices = Notice.objects.filter(
        is_active=True
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gte=now)
    )

    # Role filtering: show notices that either have no target_roles,
    # empty target_roles, or contain the user's role.
    if request.user.role:
        notices = notices.filter(
            Q(target_roles__isnull=True) |
            Q(target_roles=[]) |
            Q(target_roles__contains=request.user.role)
        )
    else:
        # If user has no role (shouldn't happen), show only unrestricted notices.
        notices = notices.filter(
            Q(target_roles__isnull=True) | Q(target_roles=[])
        )

    data = []
    for n in notices.order_by('-created_at'):
        data.append({
            'title': n.title,
            'content': n.content,
            'created_at': n.created_at.isoformat(),
            'type': n.notice_type,          # matches model field
            'important': n.important,
        })
    return Response(data)