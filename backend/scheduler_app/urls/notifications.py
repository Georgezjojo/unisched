from django.urls import path
from scheduler_app.views.notifications import *

urlpatterns = [
    # Notifications
    path('', NotificationListView.as_view(), name='notification_list'),
    path('<uuid:pk>/', NotificationDetailView.as_view(), name='notification_detail'),
    path('mark-read/', MarkAsReadView.as_view(), name='mark_as_read'),
    path('mark-all-read/', MarkAsReadView.as_view(), name='mark_all_as_read'),
    path('unread-count/', UnreadCountView.as_view(), name='unread_count'),
    
    # Clear all notifications (new)
    path('clear-all/', ClearAllNotificationsView.as_view(), name='clear_all_notifications'),
    
    # Notification preferences
    path('preferences/', NotificationPreferenceView.as_view(), name='notification_preferences'),
    
    # Send notifications
    path('send/', SendNotificationView.as_view(), name='send_notification'),
    path('send-bulk/', SendBulkNotificationView.as_view(), name='send_bulk_notification'),
    path('send-test/', SendTestNotificationView.as_view(), name='send_test_notification'),
    
    # Scheduled notifications
    path('schedule/', ScheduleNotificationView.as_view(), name='schedule_notification'),
    path('scheduled/', ScheduledNotificationListView.as_view(), name='scheduled_notification_list'),
    
    # SMS/Email status
    path('status/<uuid:pk>/', NotificationStatusView.as_view(), name='notification_status'),

    path('check-new/', CheckNewNotificationsView.as_view(), name='notification-check-new'),
]