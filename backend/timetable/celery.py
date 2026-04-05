"""
Celery configuration for timetable project.
"""

import os
from celery import Celery
from celery.schedules import crontab

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'timetable.settings')

# Create Celery app instance
app = Celery('timetable')

# Load configuration from Django settings using namespace 'CELERY'
app.config_from_object('django.conf:settings', namespace='CELERY')

# Configure beat schedule
app.conf.beat_schedule = {
    'send-scheduled-notifications': {
        'task': 'scheduler_app.tasks.send_scheduled_notifications',
        'schedule': crontab(minute='*/1'),   # every minute
    },
    'send-morning-reminders': {
        'task': 'scheduler_app.tasks.send_morning_reminders',
        'schedule': crontab(hour=6, minute=0),  # daily at 6 AM
    },
    'send-pre-class-reminders': {
        'task': 'scheduler_app.tasks.send_pre_class_reminders',
        'schedule': crontab(minute='*/5'),   # every 5 minutes
    },
    'check-venue-conflicts': {
        'task': 'scheduler_app.tasks.check_venue_conflicts',
        'schedule': crontab(minute='*/60'),  # every 60 minutes
    },
    'cleanup-old-notifications': {
        'task': 'scheduler_app.tasks.cleanup_old_notifications',
        'schedule': crontab(hour=2, minute=0),  # daily at 2 AM
    },
    'test-system-health': {
        'task': 'scheduler_app.tasks.test_system_health',
        'schedule': crontab(minute='*/15'),   # every 15 minutes
    },
}

# Auto-discover tasks in all installed apps
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    print(f'Request: {self.request!r}')