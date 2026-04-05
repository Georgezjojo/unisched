#!/usr/bin/env python
import os
import django
import random

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()

from django.utils import timezone
from scheduler_app.models import (
    Course,
    Student,
    Unit,
    StudentGroup,
    UnitGroup
)

print("\n🚀 Creating student groups...\n")


# ======================================================
# SETTINGS (reduced for testing)
# ======================================================

GROUP_SIZE = 20          # small group capacity (enough for 2-5 students)
GROUP_NAMES = ["A", "B"] # only 2 groups per year


# ======================================================
# FETCH DATA
# ======================================================

courses = Course.objects.all()
groups_created = 0


# ======================================================
# CREATE GROUPS
# ======================================================

for course in courses:
    for year in range(1,5):
        for group_letter in GROUP_NAMES:
            group_name = f"{course.code} Y{year} {group_letter}"
            group, created = StudentGroup.objects.get_or_create(
                name=group_name,
                defaults={
                    "course": course,
                    "year_of_study": year,
                    "capacity": GROUP_SIZE
                }
            )
            if created:
                groups_created += 1

print(f"✓ {groups_created} student groups created\n")


# ======================================================
# ASSIGN STUDENTS TO GROUPS
# ======================================================

print("Assigning students to groups...")

students = Student.objects.all()
assigned = 0

for student in students:
    possible_groups = StudentGroup.objects.filter(
        course=student.course,
        year_of_study=student.year_of_study
    )
    if possible_groups.exists():
        group = random.choice(list(possible_groups))
        student.group = group
        student.save()
        assigned += 1

print(f"✓ {assigned} students assigned to groups\n")


# ======================================================
# ASSIGN GROUPS TO UNITS (2‑3 units per group)
# ======================================================

print("Assigning groups to units...")

assignments_created = 0
groups = StudentGroup.objects.all()
UNITS_PER_GROUP = 3   # each group will be assigned 2‑3 units

for group in groups:
    course_units = Unit.objects.filter(
        course=group.course,
        year_of_study=group.year_of_study
    )
    if course_units.exists():
        # Take at most UNITS_PER_GROUP units, but not more than available
        num_to_assign = min(UNITS_PER_GROUP, course_units.count())
        selected_units = random.sample(list(course_units), num_to_assign)
        for unit in selected_units:
            ug, created = UnitGroup.objects.get_or_create(
                unit=unit,
                group=group
            )
            if created:
                assignments_created += 1

print(f"✓ {assignments_created} group-unit assignments created\n")

print("🎉 Student group seeding completed successfully!\n")