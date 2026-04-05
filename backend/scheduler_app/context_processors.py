# backend/scheduler_app/context_processors.py
from .models import Notification

def user_context(request):
    """Add user role and unread notifications to template context."""
    context = {}
    if request.user.is_authenticated:
        context['user_role'] = request.user.role
        # Count unread notifications (optional, for header badge)
        context['unread_notifications'] = Notification.objects.filter(
            user=request.user,
            read=False,
            is_active=True
        ).count()
    else:
        context['user_role'] = None
        context['unread_notifications'] = 0
    return context