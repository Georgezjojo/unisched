#!/usr/bin/env python
import os
import django
import random
from datetime import datetime, timedelta
from django.utils import timezone

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()

from scheduler_app.models import (
    Unit, Student, StudentUnit, Lecturer, Venue, CustomUser,
    Material, Grade, Attendance, Exam, Notice, School
)

print("\n🚀 Starting additional data seeding...\n")


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def random_date(start, end):
    return start + timedelta(
        seconds=random.randint(0, int((end - start).total_seconds()))
    )

def generate_venue_code(name: str) -> str:
    """Generate a code from venue name (max 20 chars)."""
    code = name.upper().replace(' ', '_').replace('-', '_')
    if len(code) > 20:
        code = code[:20]
    return code

# =====================================================
# VENUES
# =====================================================

print("Creating venues...")

all_schools = list(School.objects.all())
if not all_schools:
    print("❌ No schools found. Run seed_data.py first.")
    exit(1)

school_by_name = {school.name: school for school in all_schools}
default_school = all_schools[0]

def get_school_for_venue(name):
    name_lower = name.lower()
    if 'engineering' in name_lower:
        return school_by_name.get('School of Engineering', default_school)
    if 'nursing' in name_lower:
        return school_by_name.get('School of Nursing', default_school)
    if any(x in name_lower for x in ['chem', 'zoology', 'botany', 'physics', 'comp lab']):
        return school_by_name.get('School of Pure and Applied Sciences', default_school)
    return default_school

shared_patterns = ['tb', 'lt', 'abh', 'charter', 'tentatorium', 'auditorium']

venue_data = [
    ("TB 001",100),("TB 002",100),("TB 003",100),("TB 004",100),
    ("TB 005",60),("TB 006",60),("TB 007",100),("TB 008",100),
    ("TB 009",200),("TB 010",200),("TB 011",100),("TB 012",100),

    ("TB 101",100),("TB 102",100),("TB 103",100),("TB 104",100),
    ("TB 105",60),("TB 106",60),("TB 107",100),("TB 108",100),
    ("TB 109",200),("TB 110",200),("TB 111",100),("TB 112",100),

    ("TB 201",100),("TB 202",100),("TB 203",100),("TB 204",100),
    ("TB 205",60),("TB 206",60),("TB 207",100),("TB 208",100),
    ("TB 209",200),("TB 210",200),("TB 211",100),("TB 212",100),

    ("TB 301",100),("TB 302",100),("TB 303",100),("TB 304",100),
    ("TB 305",60),("TB 306",60),("TB 307",100),("TB 308",100),
    ("TB 309",200),("TB 310",200),("TB 311",100),("TB 312",100),

    ("TB 401",100),("TB 402",100),("TB 403",100),("TB 404",100),
    ("TB 405",60),("TB 406",60),("TB 407",100),("TB 408",100),
    ("TB 409",200),("TB 410",200),("TB 411",100),("TB 412",100),

    ("LT 01",400),("LT 02",400),("LT 03",400),("LT 04",400),

    ("ABH 01",70),("ABH 02",70),("ABH 03",70),("ABH 04",70),

    ("Engineering Hall 01",40),("Engineering Hall 02",40),
    ("Engineering Hall 03",40),("Engineering Hall 04",40),

    ("Engineering Lab 1",40),("Engineering Lab 2",40),

    ("Automotive Engineering Lab",200),

    ("Nursing Hall 1",40),("Nursing Hall 2",40),

    ("Nursing Skills Lab 1",40),("Nursing Skills Lab 2",40),

    ("Chem Lab 1",40),("Chem Lab 2",40),

    ("Zoology Lab",40),("Botany Lab",40),

    ("Physics Lab 1",40),("Physics Lab 2",40),

    ("Comp Lab 1",50),("Comp Lab 2",50),
    ("Comp Lab 3",50),("Comp Lab 4",50),

    ("Charter Hall",300),("Tentatorium Hall",300),
    ("Auditorium Hall 1",300),("Auditorium Hall 2",300),
]

created_count = 0

for name, capacity in venue_data:
    code = generate_venue_code(name)
    name_lower = name.lower()

    # Determine venue type
    if 'Lab' in name:
        venue_type = 'lab'
    elif 'LT' in name or 'Auditorium' in name or 'Charter' in name or 'Tentatorium' in name:
        venue_type = 'amphitheater'
    elif 'Hall' in name:
        venue_type = 'lecture_hall'
    else:
        venue_type = 'lecture_hall'

    is_shared = any(pattern in name_lower for pattern in shared_patterns)
    school = get_school_for_venue(name) if not is_shared else default_school

    venue, created = Venue.objects.get_or_create(
        name=name,
        defaults={
            'code': code,
            'venue_type': venue_type,
            'capacity': capacity,
            'location': 'Main Campus',
            'school': school,
            'facilities': [],
            'is_active': True,
            'is_shared': is_shared,
        }
    )
    if not created:
        # Update fields if changed
        if venue.capacity != capacity:
            venue.capacity = capacity
        if venue.venue_type != venue_type:
            venue.venue_type = venue_type
        if venue.school != school:
            venue.school = school
        if venue.is_shared != is_shared:
            venue.is_shared = is_shared
        venue.save()
    else:
        created_count += 1

print(f"✓ {created_count} new venues created\n")


# =====================================================
# MATERIALS
# =====================================================

print("Creating materials...")

units = list(Unit.objects.all())
lecturers = list(Lecturer.objects.all())

materials_created = 0

if units and lecturers:
    random.shuffle(units)
    for unit in units[:80]:
        lecturer = random.choice(lecturers)
        for i in range(random.randint(2,4)):
            title = f"{unit.code} Lecture {i+1}"
            obj, created = Material.objects.get_or_create(
                unit=unit,
                lecturer=lecturer,
                title=title,
                defaults={
                    "material_type": random.choice(["slides","notes","assignment","reading"]),
                    "description": "Course learning material",
                    "file_url": f"https://example.com/{unit.code}_{i}.pdf"
                }
            )
            if created:
                materials_created += 1

print(f"✓ {materials_created} materials created\n")


# =====================================================
# GRADES & ATTENDANCE
# =====================================================

print("Creating grades and attendance...")

student_units = list(StudentUnit.objects.all())

grades_created = 0
attendance_created = 0

if student_units:
    for su in student_units:
        grade, created = Grade.objects.get_or_create(
            student_unit=su,
            defaults={
                "cat1": random.randint(10,20),
                "cat2": random.randint(10,20),
                "exam": random.randint(30,60)
            }
        )
        if created:
            grades_created += 1

        if Attendance.objects.filter(student_unit=su).count() < 10:
            start = datetime(2026,1,10)
            end = datetime(2026,4,30)
            for _ in range(random.randint(8,12)):
                date = random_date(start, end).date()
                att, created = Attendance.objects.get_or_create(
                    student_unit=su,
                    date=date,
                    defaults={
                        "status": random.choice(["present","absent","late"])
                    }
                )
                if created:
                    attendance_created += 1
else:
    print("⚠️ No student-unit enrollments found. Skipping grades and attendance.")

print(f"✓ {grades_created} grades created")
print(f"✓ {attendance_created} attendance records created\n")


# =====================================================
# EXAMS (only allowed in lecture halls and amphitheaters)
# =====================================================

print("Creating exams...")

# Allowed venue types for exams: lecture_hall and amphitheater
allowed_exam_venue_types = ['lecture_hall', 'amphitheater']
venues = list(Venue.objects.filter(is_active=True, venue_type__in=allowed_exam_venue_types))
units = list(Unit.objects.all())

exams_created = 0

if venues and units:
    # If too few venues, warn
    if len(venues) < 10:
        print(f"⚠️ Only {len(venues)} suitable exam venues found. Some exams may reuse venues.")

    for unit in random.sample(units, min(40, len(units))):
        for etype in ["cat1","cat2","final"]:
            if random.random() > 0.3:
                date = random_date(datetime(2026,4,1), datetime(2026,4,30)).date()
                start_hour = random.choice([9,11,14])
                venue = random.choice(venues) if venues else None
                exam, created = Exam.objects.get_or_create(
                    unit=unit,
                    exam_type=etype,
                    date=date,
                    defaults={
                        "start_time": datetime.strptime(f"{start_hour}:00","%H:%M").time(),
                        "end_time": datetime.strptime(f"{start_hour+2}:00","%H:%M").time(),
                        "venue": venue,
                        "duration_minutes": 120
                    }
                )
                if created:
                    exams_created += 1
else:
    print("⚠️ No suitable venues or units found. Skipping exams.")

print(f"✓ {exams_created} exams created\n")


# =====================================================
# NOTICES
# =====================================================

print("Creating notices...")

admins = list(CustomUser.objects.filter(role="admin"))

notices_created = 0

for i in range(8):
    title = random.choice([
        "Exam Schedule Released",
        "Campus Maintenance",
        "Department Meeting",
        "Holiday Notice",
        "New Timetable Published",
        "Guest Lecture Announcement"
    ])
    notice, created = Notice.objects.get_or_create(
        title=title,
        defaults={
            "content": f"Important notice: {title}",
            "notice_type": random.choice(["general","exam","holiday","meeting"]),
            "important": random.choice([True,False]),
            "created_by": random.choice(admins) if admins else None
        }
    )
    if created:
        notices_created += 1

print(f"✓ {notices_created} notices created\n")

print("🎉 Additional data seeding completed successfully!\n")