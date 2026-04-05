#!/usr/bin/env python
import os
import django
import random
from datetime import time

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()
from django.utils import timezone
from scheduler_app.models import (
    Lecturer,
    Venue,
    LecturerAvailability,
    VenueAvailability,
    TimetableConstraint
)

print("\n🚀 Seeding timetable constraints...\n")

# =====================================================
# SETTINGS
# =====================================================

# Use the stored values (keys) as defined in the model's DAYS choices
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday"]

TIME_SLOTS = [
    (7, 0),
    (9, 0),
    (11, 0),
    (14, 0),
    (16, 0)
]

# =====================================================
# LECTURER AVAILABILITY
# =====================================================

print("Creating lecturer availability...")

lecturers = Lecturer.objects.all()
if not lecturers.exists():
    print("⚠️ No lecturers found. Skipping lecturer availability.")
else:
    availability_created = 0
    for lecturer in lecturers:
        available_days = random.sample(DAYS, random.randint(3, 5))
        for day in available_days:
            for hour, minute in TIME_SLOTS:
                if random.random() > 0.3:
                    start_time = time(hour, minute)
                    end_time = time(hour + 2, minute)
                    obj, created = LecturerAvailability.objects.get_or_create(
                        lecturer=lecturer,
                        day_of_week=day,
                        start_time=start_time,
                        defaults={"end_time": end_time}
                    )
                    if created:
                        availability_created += 1
    print(f"✓ {availability_created} lecturer availability records created\n")

# =====================================================
# VENUE AVAILABILITY
# =====================================================

print("Creating venue availability...")

venues = Venue.objects.filter(is_active=True)
if not venues.exists():
    print("⚠️ No active venues found. Skipping venue availability.")
else:
    venue_records = 0
    for venue in venues:
        for day in DAYS:
            for hour, minute in TIME_SLOTS:
                start_time = time(hour, minute)
                end_time = time(hour + 2, minute)
                obj, created = VenueAvailability.objects.get_or_create(
                    venue=venue,
                    day_of_week=day,
                    start_time=start_time,
                    defaults={"end_time": end_time}
                )
                if created:
                    venue_records += 1
    print(f"✓ {venue_records} venue availability records created\n")

# =====================================================
# GLOBAL TIMETABLE RULES
# =====================================================

print("Creating timetable rules...")

rules = [
    ("MAX_CLASSES_PER_DAY", "5"),
    ("MAX_CLASSES_PER_LECTURER_PER_DAY", "3"),
    ("CLASS_DURATION_MINUTES", "120"),
    ("WORKING_DAY_START", "07:00"),
    ("WORKING_DAY_END", "18:00"),
    ("LUNCH_BREAK_START", "13:00"),
    ("LUNCH_BREAK_END", "14:00"),
]

rules_created = 0
for key, value in rules:
    obj, created = TimetableConstraint.objects.get_or_create(
        key=key,
        defaults={"value": value}
    )
    if created:
        rules_created += 1

print(f"✓ {rules_created} timetable rules created\n")

print("🎉 Timetable constraints seeded successfully!\n")