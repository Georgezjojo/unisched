#!/usr/bin/env python
from django.utils import timezone
import os
import django
import random
from datetime import datetime, timedelta

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()

from scheduler_app.models import (
    CustomUser,
    Student,
    Course,
    Unit,
    StudentUnit,
    School,
    Department
)

print("\n🚀 Seeding students...\n")

# ======================================================
# SPECIFIC STUDENT DATA (George Mutua)
# ======================================================
SPECIAL_STUDENT = {
    "first_name": "George",
    "last_name": "Mutua",
    "email": "georgezjojo04@gmail.com",
    "phone_number": "0705967131",
    "password": "joja@123",
    "registration_number": "B141/24863/2022",
    "year_of_study": 4,
    "current_semester": 2,
    "enrollment_date": datetime(2022, 9, 1).date(),
    "school_name": "School of Pure and Applied Sciences",
    "department_name": "Mathematics, Computing and Information Technology",
    "course_code": "BIT"  # BSc Information Technology (updated to BIT)
}

# ======================================================
# SAMPLE NAMES FOR RANDOM STUDENTS
# ======================================================

first_names = [
    "John","Mary","Peter","Grace","Daniel","Faith","Joseph",
    "Esther","Michael","Sarah","Paul","David","James",
    "George","Kevin","Dennis","Brian","Mark","Anne",
    "Lucy","Beatrice","Janet","Ruth","Victor","Samuel"
]

last_names = [
    "Mutua","Mwangi","Otieno","Omondi","Kamau","Njoroge",
    "Achieng","Wanjiku","Odhiambo","Kiptoo","Cheruiyot",
    "Maina","Ndungu","Musyoka","Mutiso","Barasa",
    "Wamalwa","Were","Simiyu","Kariuki"
]

# ======================================================
# HELPER FUNCTIONS
# ======================================================

def random_date(start_year, end_year):
    """Generate a random date between start_year-01-01 and end_year-12-31."""
    start = datetime(start_year, 1, 1)
    end = datetime(end_year, 12, 31)
    return start + timedelta(seconds=random.randint(0, int((end - start).total_seconds())))

def generate_reg_number():
    letters = ["A","B","C","D","E"]
    letter = random.choice(letters)
    faculty_code = random.randint(100,499)
    serial = random.randint(1000,99999)
    year = random.choice([2022,2023,2024,2025,2026])
    return f"{letter}{faculty_code}/{serial}/{year}"

# ======================================================
# FETCH DATA
# ======================================================

all_courses = list(Course.objects.all())
all_units = list(Unit.objects.all())

if not all_courses:
    print("❌ No courses found. Run seed_data.py first.")
    exit()

if not all_units:
    print("❌ No units found. Run seed_units.py first.")
    exit()

# ======================================================
# CREATE THE SPECIFIC STUDENT (George Mutua)
# ======================================================

print("📌 Creating specific student (George Mutua) if not already present...")

try:
    # Find the course by code (updated to BIT)
    course = Course.objects.get(code=SPECIAL_STUDENT["course_code"])
except Course.DoesNotExist:
    print(f"❌ Course with code '{SPECIAL_STUDENT['course_code']}' not found. Cannot create George Mutua.")
    exit()

# Check if the student already exists (by email)
user, user_created = CustomUser.objects.get_or_create(
    email=SPECIAL_STUDENT["email"],
    defaults={
        "username": SPECIAL_STUDENT["email"],
        "first_name": SPECIAL_STUDENT["first_name"],
        "last_name": SPECIAL_STUDENT["last_name"],
        "phone_number": SPECIAL_STUDENT["phone_number"],
        "role": "student",
        "is_active": True
    }
)

if user_created:
    user.set_password(SPECIAL_STUDENT["password"])
    user.save()
    print(f"  ✅ Created user: {SPECIAL_STUDENT['email']}")
else:
    print(f"  ℹ️ User already exists: {SPECIAL_STUDENT['email']}")

# Create student profile
student, student_created = Student.objects.get_or_create(
    user=user,
    defaults={
        "registration_number": SPECIAL_STUDENT["registration_number"],
        "course": course,
        "year_of_study": SPECIAL_STUDENT["year_of_study"],
        "current_semester": SPECIAL_STUDENT["current_semester"],
        "enrollment_date": SPECIAL_STUDENT["enrollment_date"],
    }
)

if student_created:
    print(f"  ✅ Created student: {SPECIAL_STUDENT['first_name']} {SPECIAL_STUDENT['last_name']} (Reg: {SPECIAL_STUDENT['registration_number']})")
else:
    print(f"  ℹ️ Student already exists: {SPECIAL_STUDENT['registration_number']}")

# ======================================================
# CREATE RANDOM STUDENTS (2-5 per course)
# ======================================================

students_created = 0
STUDENTS_PER_COURSE_MIN = 2
STUDENTS_PER_COURSE_MAX = 5

print("\n📌 Creating random students (2-5 per course)...")

for course in all_courses:
    # Number of students to create for this course
    num_for_course = random.randint(STUDENTS_PER_COURSE_MIN, STUDENTS_PER_COURSE_MAX)
    for i in range(num_for_course):
        first = random.choice(first_names)
        last = random.choice(last_names)
        email = f"{first.lower()}.{last.lower()}{i}_{course.id}@student.embu.ac.ke"

        # Skip if email matches the special one
        if email == SPECIAL_STUDENT["email"]:
            continue

        user, created = CustomUser.objects.get_or_create(
            email=email,
            defaults={
                "username": email,
                "first_name": first,
                "last_name": last,
                "role": "student",
                "is_active": True
            }
        )

        if created:
            user.set_password("password123")
            user.save()

        reg_number = generate_reg_number()
        enrollment_date = random_date(2022, 2026).date()
        year_of_study = random.randint(1, 4)
        current_semester = random.choice([1, 2])

        student, created = Student.objects.get_or_create(
            user=user,
            defaults={
                "registration_number": reg_number,
                "course": course,
                "year_of_study": year_of_study,
                "current_semester": current_semester,
                "enrollment_date": enrollment_date,
            }
        )

        if created:
            students_created += 1

print(f"✓ {students_created} new random students created\n")

# ======================================================
# ENROLL STUDENTS IN UNITS (year & semester appropriate)
# ======================================================

print("Enrolling students in units (based on year and semester)...")

all_students = list(Student.objects.all())
enrollments = 0

for student in all_students:
    # Get units for this student's course, year, and current semester
    units_for_student = Unit.objects.filter(
        course=student.course,
        year_of_study=student.year_of_study,
        semester=student.current_semester
    )
    if units_for_student.exists():
        # Enroll in all units of that semester (for simplicity)
        for unit in units_for_student:
            obj, created = StudentUnit.objects.get_or_create(
                student=student,
                unit=unit
            )
            if created:
                enrollments += 1
    else:
        print(f"  ⚠️ No units found for {student.user.email} (Y{student.year_of_study}S{student.current_semester})")

print(f"✓ {enrollments} student unit enrollments created\n")

print("🎉 Student seeding completed successfully!\n")