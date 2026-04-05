# backend/seed_special_roles.py
"""
Seed script for special role users (e.g., university timetabler).
Run with: python seed_special_roles.py
"""
from django.utils import timezone
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'timetable.settings')
django.setup()

from django.contrib.auth import get_user_model
from scheduler_app.models import NotificationPreference

User = get_user_model()

def main():
    print('Seeding special roles...')

    # Define user details
    user_data = {
        'email': 'nextjojo2042@gmail.com',
        'username': 'nextjojo2042@gmail.com',
        'first_name': 'Martin',
        'last_name': 'Mwanzia',
        'phone_number': '+254705967131',
        'role': 'university_timetabler',
        'password': 'martin@321',
    }

    # Create user if not exists
    user, created = User.objects.get_or_create(
        email=user_data['email'],
        defaults={
            'username': user_data['username'],
            'first_name': user_data['first_name'],
            'last_name': user_data['last_name'],
            'phone_number': user_data['phone_number'],
            'role': user_data['role'],
            'is_active': True,
        }
    )

    if created:
        user.set_password(user_data['password'])
        user.save()
        print(f'Created user: {user.email} (role: university_timetabler)')
    else:
        # Update existing user if needed
        changed = False
        if user.first_name != user_data['first_name']:
            user.first_name = user_data['first_name']
            changed = True
        if user.last_name != user_data['last_name']:
            user.last_name = user_data['last_name']
            changed = True
        if user.phone_number != user_data['phone_number']:
            user.phone_number = user_data['phone_number']
            changed = True
        if user.role != user_data['role']:
            user.role = user_data['role']
            changed = True
        if user.username != user_data['username']:
            user.username = user_data['username']
            changed = True
        if changed:
            user.save()
            print(f'Updated existing user: {user.email}')
        else:
            print(f'User already exists: {user.email}')

    # Create notification preferences if not exist
    prefs, pref_created = NotificationPreference.objects.get_or_create(user=user)
    if pref_created:
        print(f'Created notification preferences for {user.email}')

    print('Special roles seeding completed.')

if __name__ == '__main__':
    main()