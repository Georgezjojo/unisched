from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from datetime import datetime, timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from ..models import *
from ..serializers import *
from ..ai_scheduler.notification_engine import NotificationEngine
from .permissions import *

User = get_user_model()


class MarkSingleAsReadView(APIView):
    """
    Mark a specific notification as read (by UUID in URL).
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(Notification, notification_id=pk, user=request.user)
        if not notification.read:
            notification.read = True
            notification.save()
        return Response({
            'success': True,
            'message': 'Notification marked as read'
        })


class NotificationListView(generics.ListAPIView):
    """
    List notifications for the authenticated user.
    Supports filtering by read status and notification type.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        user = self.request.user

        # Filter by read status if provided
        read_status = self.request.query_params.get('read')
        queryset = Notification.objects.filter(user=user)

        if read_status is not None:
            if read_status.lower() == 'true':
                queryset = queryset.filter(read=True)
            elif read_status.lower() == 'false':
                queryset = queryset.filter(read=False)

        # Filter by notification type if provided
        notification_type = self.request.query_params.get('type')
        if notification_type:
            queryset = queryset.filter(notification_type=notification_type)

        # Order by creation date (newest first)
        return queryset.order_by('-created_at')


class NotificationDetailView(generics.RetrieveAPIView):
    """
    Retrieve a single notification and mark it as read.
    Uses the UUID (notification_id) as lookup field.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer
    lookup_field = 'notification_id'
    lookup_url_kwarg = 'pk'  # <-- added to match URL pattern

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if not instance.read:
            instance.read = True
            instance.save()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)


class MarkAsReadView(APIView):
    """
    Mark one or all notifications as read.
    Expects a list of notification_ids (UUIDs), or empty list to mark all as read.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        notification_ids = request.data.get('notification_ids', [])

        if not notification_ids:
            # Mark all as read
            updated = Notification.objects.filter(user=request.user, read=False).update(read=True)
            count = updated
        else:
            # Mark specific notifications as read
            notifications = Notification.objects.filter(
                user=request.user,
                notification_id__in=notification_ids
            )
            count = notifications.count()
            notifications.update(read=True)

        return Response({
            'success': True,
            'message': f'Marked {count} notification(s) as read'
        })


class UnreadCountView(APIView):
    """
    Get the count of unread notifications and a few urgent ones.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(user=request.user, read=False).count()

        # Check for urgent notifications (optional)
        urgent_notifications = Notification.objects.filter(
            user=request.user,
            read=False,
            notification_type__in=['venue_change', 'class_reminder']
        ).order_by('-created_at')[:5]

        urgent_list = NotificationSerializer(urgent_notifications, many=True).data

        return Response({
            'count': count,
            'urgent': urgent_list
        })


class NotificationPreferenceView(APIView):
    """
    Get or update the current user's notification preferences.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            preferences = NotificationPreference.objects.get(user=request.user)
            serializer = NotificationPreferenceSerializer(preferences)
            return Response({
                'success': True,
                'preferences': serializer.data
            })
        except NotificationPreference.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Notification preferences not found'
            }, status=404)

    def put(self, request):
        try:
            preferences = NotificationPreference.objects.get(user=request.user)
            serializer = NotificationPreferenceSerializer(preferences, data=request.data, partial=True)

            if serializer.is_valid():
                serializer.save()
                return Response({
                    'success': True,
                    'message': 'Preferences updated successfully',
                    'preferences': serializer.data
                })

            return Response({
                'success': False,
                'message': 'Invalid data',
                'errors': serializer.errors
            }, status=400)

        except NotificationPreference.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Notification preferences not found'
            }, status=404)


class SendNotificationView(APIView):
    """
    Send a notification to one or more users.
    Supports:
      - Specific user_ids (list of integers)
      - Role‑based targeting: target_role with optional school_id, department_id, course_id
    Respects each user's notification preferences.
    """
    permission_classes = [IsAuthenticated, CanSendNotifications]

    def post(self, request):
        serializer = NotificationSendSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Invalid data',
                'errors': serializer.errors
            }, status=400)

        validated = serializer.validated_data
        user_ids = validated.get('user_ids', [])
        target_role = validated.get('target_role')
        school_id = validated.get('school_id')
        department_id = validated.get('department_id')
        course_id = validated.get('course_id')
        channel = validated.get('channel', 'email')
        notification_type = validated['notification_type']
        title = validated['title']
        message = validated['message']
        data = validated.get('data', {})

        # Build the recipient user queryset
        users_qs = User.objects.none()

        # 1. Specific user_ids
        if user_ids:
            users_qs = users_qs.union(User.objects.filter(id__in=user_ids))

        # 2. Role‑based targeting
        if target_role:
            role_qs = User.objects.filter(role=target_role)

            if target_role == 'student':
                student_qs = Student.objects.all()
                if course_id:
                    student_qs = student_qs.filter(course_id=course_id)
                if department_id:
                    student_qs = student_qs.filter(course__department_id=department_id)
                if school_id:
                    student_qs = student_qs.filter(course__department__school_id=school_id)
                role_qs = role_qs.filter(id__in=student_qs.values('user_id'))
            else:
                # For non‑students, filter via Lecturer and its many‑to‑many department assignments
                lecturer_qs = Lecturer.objects.all()
                if department_id:
                    lecturer_qs = lecturer_qs.filter(department_assignments__department_id=department_id)
                if school_id:
                    lecturer_qs = lecturer_qs.filter(department_assignments__department__school_id=school_id)
                if target_role in ['lecturer', 'hod', 'university_timetabler']:
                    role_qs = role_qs.filter(id__in=lecturer_qs.values('user_id'))
                # For admin, no further filtering (they are not in Lecturer)

            users_qs = users_qs.union(role_qs)

        # If no recipients, return error
        if not users_qs.exists():
            return Response({
                'success': False,
                'message': 'No valid recipients found for the given criteria.'
            }, status=400)

        # Check permission: the user must be allowed to send to these recipients.
        # The permission class already did a coarse check; we can optionally add finer checks here.
        # For now, we rely on CanSendNotifications.

        # Create notifications respecting preferences
        notifications_created = 0
        for user in users_qs.distinct():
            prefs, _ = NotificationPreference.objects.get_or_create(user=user)

            channels_to_use = []
            if channel == 'all':
                if prefs.sms_notifications and user.phone_number:
                    channels_to_use.append('sms')
                if prefs.email_notifications and user.email:
                    channels_to_use.append('email')
                if prefs.push_notifications:
                    channels_to_use.append('push')
            else:
                # Single channel
                if (channel == 'sms' and prefs.sms_notifications and user.phone_number) or \
                   (channel == 'email' and prefs.email_notifications and user.email) or \
                   (channel == 'push' and prefs.push_notifications):
                    channels_to_use = [channel]

            for ch in channels_to_use:
                Notification.objects.create(
                    user=user,
                    notification_type=notification_type,
                    channel=ch,
                    title=title,
                    message=message,
                    data=data,
                    scheduled_for=timezone.now()
                )
                notifications_created += 1

        return Response({
            'success': True,
            'message': f'Notification created for {notifications_created} user(s)'
        })


class SendBulkNotificationView(APIView):
    """
    Handle bulk notifications (e.g., CSV upload). Not implemented.
    """
    permission_classes = [IsAuthenticated, CanSendNotifications]

    def post(self, request):
        return Response({
            'success': False,
            'message': 'Bulk notification feature not implemented yet'
        }, status=501)


class SendTestNotificationView(APIView):
    """
    Send a test notification to the current user.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        channel = request.data.get('channel', 'email')
        engine = NotificationEngine()

        if channel == 'sms' and request.user.phone_number:
            success, _ = engine.send_sms(
                request.user.phone_number,
                'Test notification from University Timetable System'
            )
        elif channel == 'email' and request.user.email:
            success, _ = engine.send_email(
                request.user.email,
                'Test Notification',
                'This is a test notification from the University Timetable System.'
            )
        else:
            return Response({
                'success': False,
                'message': f'Cannot send {channel} notification. Check your contact information.'
            }, status=400)

        if success:
            return Response({
                'success': True,
                'message': f'Test {channel} notification sent successfully'
            })
        else:
            return Response({
                'success': False,
                'message': f'Failed to send test {channel} notification'
            }, status=500)


class ScheduleNotificationView(APIView):
    """
    Schedule a notification for future delivery.
    """
    permission_classes = [IsAuthenticated, CanSendNotifications]

    def post(self, request):
        scheduled_time = request.data.get('scheduled_for')

        if not scheduled_time:
            return Response({
                'success': False,
                'message': 'Scheduled time is required'
            }, status=400)

        try:
            # Parse the ISO string and make it timezone-aware if needed
            dt = datetime.fromisoformat(scheduled_time.replace('Z', '+00:00'))
            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt, timezone.get_current_timezone())
            scheduled_datetime = dt

            if scheduled_datetime <= timezone.now():
                return Response({
                    'success': False,
                    'message': 'Scheduled time must be in the future'
                }, status=400)

            # Create the notification (this example creates for the current user only; adjust as needed)
            notification = Notification.objects.create(
                user=request.user,
                notification_type=request.data.get('type', 'system_alert'),
                channel=request.data.get('channel', 'email'),
                title=request.data.get('title', 'Scheduled Notification'),
                message=request.data.get('message', ''),
                data=request.data.get('data', {}),
                scheduled_for=scheduled_datetime
            )

            return Response({
                'success': True,
                'message': 'Notification scheduled successfully',
                'notification_id': str(notification.notification_id),
                'scheduled_for': notification.scheduled_for
            })

        except ValueError:
            return Response({
                'success': False,
                'message': 'Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)'
            }, status=400)


class ScheduledNotificationListView(generics.ListAPIView):
    """
    List all scheduled (future) notifications.
    """
    permission_classes = [IsAuthenticated, CanSendNotifications]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(
            scheduled_for__gt=timezone.now(),
            sent_at__isnull=True
        ).order_by('scheduled_for')


class NotificationStatusView(APIView):
    """
    Get detailed status of a specific notification.
    """
    permission_classes = [IsAuthenticated, CanSendNotifications]

    def get(self, request, pk):
        try:
            notification = Notification.objects.get(notification_id=pk)

            status_info = {
                'id': str(notification.notification_id),
                'user': notification.user.username,
                'type': notification.notification_type,
                'channel': notification.channel,
                'scheduled_for': notification.scheduled_for,
                'sent_at': notification.sent_at,
                'sent_via_sms': notification.sent_via_sms,
                'sent_via_email': notification.sent_via_email,
                'read': notification.read,
                'delivery_status': 'pending'
            }

            if notification.sent_at:
                if notification.channel == 'sms' and notification.sent_via_sms:
                    status_info['delivery_status'] = 'sms_delivered'
                elif notification.channel == 'email' and notification.sent_via_email:
                    status_info['delivery_status'] = 'email_delivered'
                elif notification.channel == 'all':
                    if notification.sent_via_sms and notification.sent_via_email:
                        status_info['delivery_status'] = 'all_delivered'
                    elif notification.sent_via_sms:
                        status_info['delivery_status'] = 'sms_delivered'
                    elif notification.sent_via_email:
                        status_info['delivery_status'] = 'email_delivered'

            return Response({
                'success': True,
                'status': status_info
            })

        except Notification.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Notification not found'
            }, status=404)


# ==================== VIEW TO HANDLE CHECK-NEW POLLING ====================
class CheckNewNotificationsView(APIView):
    """
    Placeholder view for checking new notifications.
    Returns has_new=False to avoid 404 errors from frontend polling.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # In a real implementation, you would check for notifications newer than last check.
        # For now, just return false.
        return Response({
            'has_new': False
        })


# ==================== NEW VIEW TO CLEAR ALL NOTIFICATIONS ====================
class ClearAllNotificationsView(APIView):
    """
    Clear all notifications for the current user.
    Deletes all notifications (or marks as inactive – here we delete).
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        # Delete all notifications for the user
        deleted_count, _ = Notification.objects.filter(user=request.user).delete()
        return Response({
            'success': True,
            'message': f'Cleared {deleted_count} notifications'
        })