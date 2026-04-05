from django import forms
from django.contrib.auth import get_user_model
from .models import Student, Lecturer, NotificationPreference

User = get_user_model()

class UserProfileForm(forms.ModelForm):
    """Form for updating user profile (excluding email and role)."""
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'phone_number', 'profile_picture']

    def clean_phone_number(self):
        phone = self.cleaned_data.get('phone_number')
        # Optional: add validation for Kenyan phone numbers
        return phone

class StudentProfileForm(forms.ModelForm):
    """Additional fields for students."""
    class Meta:
        model = Student
        fields = ['registration_number', 'year_of_study', 'course']

class LecturerProfileForm(forms.ModelForm):
    """Additional fields for lecturers."""
    class Meta:
        model = Lecturer
        fields = ['title', 'specialization', 'max_weekly_hours', 'office_location']

class ContactForm(forms.Form):
    """Contact form for help & support."""
    email = forms.EmailField()
    subject = forms.CharField(max_length=200)
    message = forms.CharField(widget=forms.Textarea)
    priority = forms.ChoiceField(choices=[
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent')
    ], required=False)

class NotificationPreferenceForm(forms.ModelForm):
    """Form for updating notification preferences."""
    class Meta:
        model = NotificationPreference
        fields = [
            'email_notifications', 'sms_notifications', 'push_notifications',
            'morning_reminder', 'pre_class_reminder', 'venue_change_alerts',
            'timetable_update_alerts'
        ]