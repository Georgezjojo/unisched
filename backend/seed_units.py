#!/usr/bin/env python
import os
import django
import random

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()

from scheduler_app.models import Course, Unit
from django.utils import timezone
print("\n🚀 Generating units for all courses...\n")

# =========================================================
# LARGE POOL OF UNIT NAMES
# =========================================================

unit_names = [
    # Computing
    "Introduction to Programming",
    "Programming II",
    "Object Oriented Programming",
    "Data Structures",
    "Algorithms",
    "Operating Systems",
    "Database Systems",
    "Computer Networks",
    "Software Engineering",
    "Artificial Intelligence",
    "Machine Learning",
    "Cyber Security",
    "Web Development",
    "Mobile Application Development",
    "Cloud Computing",
    "Human Computer Interaction",
    "Systems Analysis and Design",
    "Distributed Systems",
    "Computer Graphics",
    "Compiler Design",
    "Digital Electronics",
    "Embedded Systems",
    "Computer Architecture",
    "Data Mining",
    "Information Security",
    "Parallel Computing",
    # Mathematics
    "Calculus I",
    "Calculus II",
    "Linear Algebra",
    "Discrete Mathematics",
    "Numerical Methods",
    "Probability Theory",
    "Statistical Methods",
    "Mathematical Modelling",
    "Graph Theory",
    # Business
    "Principles of Management",
    "Business Communication",
    "Entrepreneurship",
    "Project Management",
    "Financial Accounting",
    "Marketing Management",
    "Human Resource Management",
    "Strategic Management",
    "Corporate Finance",
    "Business Law",
    "Economics",
    "Taxation",
    "Auditing",
    "Business Analytics",
    # Law
    "Law of Contract",
    "Constitutional Law",
    "Administrative Law",
    "International Law",
    "Criminal Law",
    "Property Law",
    "Commercial Law",
    "Human Rights Law",
    # Agriculture
    "Crop Production",
    "Soil Science",
    "Animal Production",
    "Agricultural Economics",
    "Farm Management",
    "Horticulture",
    "Irrigation Systems",
    # Health
    "Community Health",
    "Public Health",
    "Nursing Practice",
    "Medical Microbiology",
    "Pharmacology",
    "Clinical Medicine",
    "Nutrition and Dietetics",
    # Science
    "Environmental Management",
    "Physics Laboratory",
    "Organic Chemistry",
    "Inorganic Chemistry",
    "Biochemistry",
    "Genetics",
    "Microbiology",
    "Ecology",
    # Research
    "Research Methods",
    "Undergraduate Project",
    "Innovation and Technology"
]

# =========================================================
# UNIT GENERATION STRUCTURE
# =========================================================

courses = Course.objects.all()
total_created = 0

# Helper to ensure unit code does not exceed max length (20)
def make_code(prefix, counter):
    """
    Build unit code from course prefix and 3‑digit counter.
    If prefix is too long, truncate to fit within 20 chars.
    """
    code = f"{prefix}{counter:03d}"
    if len(code) > 20:
        # Need to truncate prefix
        max_prefix_len = 20 - 3
        prefix = prefix[:max_prefix_len]
        code = f"{prefix}{counter:03d}"
    return code

# Configuration: units per semester (set to 4 for testing)
UNITS_PER_SEMESTER = 4

for course in courses:
    prefix = course.code
    count_created = 0
    code_counter = 1

    # 4 years
    for year in range(1, 5):
        # 2 semesters per year
        for semester in [1, 2]:
            # Create UNITS_PER_SEMESTER units per semester
            for unit_index in range(1, UNITS_PER_SEMESTER + 1):
                code = make_code(prefix, code_counter)
                code_counter += 1

                name = random.choice(unit_names)

                unit_type = random.choices(
                    ["core", "elective"],
                    weights=[80, 20]
                )[0]

                obj, created = Unit.objects.get_or_create(
                    code=code,
                    defaults={
                        "name": name,
                        "course": course,
                        "semester": semester,
                        "year_of_study": year,
                        "credit_hours": random.choice([2,3,4]),
                        "weekly_hours": random.choice([2,3,4]),
                        "unit_type": unit_type,
                    }
                )

                if created:
                    count_created += 1

    print(
        f"✓ {course.name}: created {count_created} units "
        f"(total now {Unit.objects.filter(course=course).count()})"
    )
    total_created += count_created

print(f"\n🎉 SUCCESS: {total_created} units created across all courses.\n")
print(f"⚠️  NOTE: Each course now has {UNITS_PER_SEMESTER} units per semester ({UNITS_PER_SEMESTER*8} per course) for easier testing.\n")