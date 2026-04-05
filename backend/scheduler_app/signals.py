from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from .models import CustomUser, Student, Lecturer, NotificationPreference, Notification

@receiver(post_save, sender=CustomUser)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Create related profiles when a user is created.
    """
    if created:
        # Create notification preferences for all users
        NotificationPreference.objects.create(user=instance)
        
        # Send welcome email
        if instance.email:
            try:
                send_mail(
                    'Welcome to University Timetable System',
                    f'Dear {instance.get_full_name() or instance.username},\n\n'
                    f'Welcome to the University of Embu Timetable System.\n'
                    f'Your account has been created successfully.\n\n'
                    f'Role: {instance.get_role_display()}\n'
                    f'Username: {instance.username}\n\n'
                    f'Please login to access the system.\n\n'
                    f'Best regards,\n'
                    f'University Timetable Team',
                    settings.DEFAULT_FROM_EMAIL,
                    [instance.email],
                    fail_silently=True,
                )
            except Exception as e:
                print(f"Failed to send welcome email: {e}")

@receiver(post_save, sender=CustomUser)
def save_user_profile(sender, instance, **kwargs):
    """
    Save related profiles when user is saved.
    """
    if hasattr(instance, 'notification_preferences'):
        instance.notification_preferences.save()

@receiver(post_save, sender=Student)
def create_student_notification(sender, instance, created, **kwargs):
    """
    Send notification when student is registered.
    """
    if created:
        Notification.objects.create(
            user=instance.user,
            notification_type='system_alert',
            channel='email',
            title='Student Registration Complete',
            message=f'Your student registration is complete. Registration number: {instance.registration_number}',
            data={'registration_number': instance.registration_number},
            scheduled_for=timezone.now()
        )

@receiver(post_save, sender=Lecturer)
def create_lecturer_notification(sender, instance, created, **kwargs):
    """
    Send notification when lecturer is registered.
    """
    if created:
        # Get primary department name if available, otherwise generic
        primary_dept = instance.primary_department()
        dept_name = primary_dept.name if primary_dept else "your department"
        Notification.objects.create(
            user=instance.user,
            notification_type='system_alert',
            channel='email',
            title='Lecturer Registration Complete',
            message=f'Your lecturer profile has been created in {dept_name} department.',
            data={'department': dept_name},
            scheduled_for=timezone.now()
        )

@receiver(pre_save, sender=CustomUser)
def user_role_changed(sender, instance, **kwargs):
    """
    Handle role changes and send notification.
    """
    if instance.pk:
        try:
            old_user = CustomUser.objects.get(pk=instance.pk)
            if old_user.role != instance.role:
                Notification.objects.create(
                    user=instance,
                    notification_type='system_alert',
                    channel='email',
                    title='Role Updated',
                    message=f'Your role has been changed from {old_user.role} to {instance.role}.',
                    data={'old_role': old_user.role, 'new_role': instance.role},
                    scheduled_for=timezone.now()
                )
        except CustomUser.DoesNotExist:
            pass