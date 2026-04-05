#!/usr/bin/env python
import os
import django
import random

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()

from django.utils import timezone
from django.contrib.auth import get_user_model
from scheduler_app.models import (
    CustomUser,
    Lecturer,
    LecturerDepartment,
    Department,
    Unit,
    School
)

User = get_user_model()

print("\n🚀 Seeding lecturers and teaching assignments...\n")

# =====================================================
# SPECIFIC LECTURER (Ashley Kipngetich)
# =====================================================
SPECIFIC_LECTURER = {
    "first_name": "Ashley",
    "last_name": "Kipngetich",
    "email": "nextjojo2040@gmail.com",
    "phone": "0796916029",
    "password": "ash@123",
    "department_name": "Mathematics, Computing and Information Technology",
    "school_name": "School of Pure and Applied Sciences"
}

# =====================================================
# SAMPLE NAMES FOR RANDOM LECTURERS
# =====================================================
first_names = [
    "James","John","Mary","Grace","Peter","Daniel","Michael",
    "Joseph","David","Sarah","Esther","Faith","Samuel","Paul",
    "George","Mark","Victor","Stephen","Patrick","Brian",
    "Linda","Lucy","Ruth","Beatrice","Anne","Janet","Kevin",
    "Kennedy","Dennis","Chris","Philip","Martin","Joel"
]

last_names = [
    "Mutua","Otieno","Mwangi","Omondi","Kamau","Njoroge",
    "Wanjiku","Achieng","Kiptoo","Cheruiyot","Odhiambo",
    "Mwende","Musyoka","Mutiso","Ndungu","Maina",
    "Wamalwa","Barasa","Simiyu","Were","Kariuki"
]

# =====================================================
# FETCH DATA
# =====================================================
departments = list(Department.objects.all())
units = list(Unit.objects.all())
schools = list(School.objects.all())

if not departments:
    print("❌ No departments found. Run seed_data.py first.")
    exit()

if not units:
    print("❌ No units found. Run seed_units.py first.")
    exit()

# Build mapping of unit -> school (via course -> department -> school)
unit_school_map = {}
for unit in units:
    unit_school_map[unit] = unit.course.department.school

# =====================================================
# CREATE SPECIFIC LECTURER (Ashley)
# =====================================================
print("📌 Creating specific lecturer (Ashley Kipngetich)...")

try:
    target_dept = Department.objects.get(
        name=SPECIFIC_LECTURER["department_name"],
        school__name=SPECIFIC_LECTURER["school_name"]
    )
except Department.DoesNotExist:
    print(f"⚠️ Department '{SPECIFIC_LECTURER['department_name']}' in school '{SPECIFIC_LECTURER['school_name']}' not found. Cannot create Ashley.")
    target_dept = None

if target_dept:
    user, created = User.objects.get_or_create(
        email=SPECIFIC_LECTURER["email"],
        defaults={
            "username": SPECIFIC_LECTURER["email"],
            "first_name": SPECIFIC_LECTURER["first_name"],
            "last_name": SPECIFIC_LECTURER["last_name"],
            "phone_number": SPECIFIC_LECTURER["phone"],
            "role": "lecturer",
            "is_active": True,
        }
    )
    if created:
        user.set_password(SPECIFIC_LECTURER["password"])
        user.save()
        print(f"  ✅ Created user: {SPECIFIC_LECTURER['email']}")
    else:
        print(f"  ℹ️ User already exists: {SPECIFIC_LECTURER['email']}")

    lecturer, created = Lecturer.objects.get_or_create(
        user=user,
        defaults={}
    )
    if created:
        print(f"  ✅ Created lecturer profile for {user.email}")
    else:
        print(f"  ℹ️ Lecturer profile already exists for {user.email}")

    existing_assignments = lecturer.department_assignments.filter(department=target_dept)
    if not existing_assignments.exists():
        is_primary = not lecturer.department_assignments.exists()
        LecturerDepartment.objects.create(
            lecturer=lecturer,
            department=target_dept,
            is_primary=is_primary
        )
        print(f"  🔗 Added {user.email} to department {target_dept.name} (primary={is_primary})")
    else:
        print(f"  ℹ️ {user.email} already in department {target_dept.name}")

# =====================================================
# CREATE RANDOM LECTURERS (2-3 per department)
# =====================================================
lecturers_per_department = 3  # 2-3 per department
created_lecturers = 0

print(f"\n📌 Creating up to {lecturers_per_department} random lecturers per department...")

lecturer_list = []

# We'll create a mapping from department to a list of lecturers in that department
dept_lecturers = {dept: [] for dept in departments}

for dept in departments:
    # For this department, create 2-3 lecturers
    num_for_dept = random.randint(2, 3)
    for i in range(num_for_dept):
        first = random.choice(first_names)
        last = random.choice(last_names)
        email = f"{first.lower()}.{last.lower()}{i}_{dept.id}@embu.ac.ke"

        # Skip if email matches specific lecturer
        if email == SPECIFIC_LECTURER["email"]:
            continue

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": email,
                "first_name": first,
                "last_name": last,
                "role": "lecturer",
                "is_active": True
            }
        )
        if created:
            user.set_password("password123")
            user.save()

        lecturer, created = Lecturer.objects.get_or_create(
            user=user,
            defaults={}
        )
        if created:
            created_lecturers += 1

        # Assign to this department (primary if first)
        is_primary = not lecturer.department_assignments.exists()
        LecturerDepartment.objects.create(
            lecturer=lecturer,
            department=dept,
            is_primary=is_primary
        )

        # Store for later use
        lecturer_list.append(lecturer)
        dept_lecturers[dept].append(lecturer)

print(f"✓ {created_lecturers} new random lecturers created\n")

# Add the specific lecturer to the list if it exists
if target_dept:
    specific_lecturer_obj = Lecturer.objects.filter(user__email=SPECIFIC_LECTURER["email"]).first()
    if specific_lecturer_obj:
        lecturer_list.append(specific_lecturer_obj)
        dept_lecturers[target_dept].append(specific_lecturer_obj)

# =====================================================
# INCLUDE HODs AND Deans AS LECTURERS
# =====================================================
print("📌 Including HODs and Deans as lecturers...")

# Get all users with role 'hod' or 'dean'
hod_users = User.objects.filter(role='hod')
dean_users = User.objects.filter(role='dean')

# Helper to add a user to lecturer list and department mapping
def add_user_as_lecturer(user, role_name):
    # Ensure lecturer profile exists
    lecturer, created = Lecturer.objects.get_or_create(user=user)
    if created:
        print(f"  ✅ Created lecturer profile for {role_name} {user.email}")
    if lecturer not in lecturer_list:
        lecturer_list.append(lecturer)

    # Ensure they have a primary department (if not, assign one)
    primary = lecturer.primary_department()
    if not primary:
        # For HODs, they already have a department from seed_hods_deans,
        # but we can try to find one if missing.
        if user.role == 'hod':
            hod_dept = Department.objects.filter(hod=user).first()
            if hod_dept:
                LecturerDepartment.objects.create(
                    lecturer=lecturer,
                    department=hod_dept,
                    is_primary=True
                )
                print(f"    🔗 Assigned HOD {user.email} to department {hod_dept.name} (primary)")
                primary = hod_dept
        elif user.role == 'dean':
            # Find a department in the dean's school
            school = user.dean_of.first()
            if school:
                dept = Department.objects.filter(school=school).first()
                if dept:
                    LecturerDepartment.objects.create(
                        lecturer=lecturer,
                        department=dept,
                        is_primary=True
                    )
                    print(f"    🔗 Assigned Dean {user.email} to department {dept.name} (primary)")
                    primary = dept

    # Add to dept_lecturers mapping if we have a primary department
    if primary:
        if primary not in dept_lecturers:
            dept_lecturers[primary] = []
        if lecturer not in dept_lecturers[primary]:
            dept_lecturers[primary].append(lecturer)

# Add HODs
for user in hod_users:
    add_user_as_lecturer(user, 'HOD')
# Add Deans
for user in dean_users:
    add_user_as_lecturer(user, 'Dean')

print(f"✓ Total lecturers now: {len(lecturer_list)}\n")

# =====================================================
# ASSIGN UNITS TO LECTURERS (School-aware)
# =====================================================
print("Assigning lecturers to units (school‑aware)...")

assignments = 0

# First pass: for each lecturer, assign 2-4 units from their primary department's school
for lecturer in lecturer_list:
    # Get the lecturer's primary department's school
    primary = lecturer.primary_department()
    if not primary:
        continue
    lecturer_school = primary.school

    # Filter units that belong to this school
    school_units = [u for u in units if unit_school_map.get(u) == lecturer_school]
    if not school_units:
        continue

    # Assign 2-4 units (or less if not enough)
    max_assign = min(4, len(school_units))
    if max_assign < 2:
        continue
    num_to_assign = random.randint(2, max_assign)
    # Avoid assigning the same unit to the same lecturer multiple times
    # Choose units not already assigned to this lecturer
    already_assigned = set(lecturer.teachable_units.values_list('unit_id', flat=True))
    available = [u for u in school_units if u.pk not in already_assigned]
    if len(available) < num_to_assign:
        # If not enough, take what's available
        num_to_assign = len(available)
    if num_to_assign > 0:
        units_to_assign = random.sample(available, num_to_assign)
        for unit in units_to_assign:
            if not unit.qualified_lecturers.filter(lecturer=lecturer).exists():
                unit.qualified_lecturers.create(lecturer=lecturer)
                assignments += 1

print(f"✓ {assignments} lecturer-unit assignments created (school‑aware)\n")

# Second pass: ensure every unit has at least one lecturer
print("Ensuring every unit has at least one lecturer...")
units_without_lecturers = [u for u in units if u.qualified_lecturers.count() == 0]
if units_without_lecturers:
    print(f"Found {len(units_without_lecturers)} units with no lecturers. Assigning...")
    for unit in units_without_lecturers:
        unit_school = unit_school_map[unit]
        # Find any lecturer in that school
        potential_lecturers = []
        for lec in lecturer_list:
            primary = lec.primary_department()
            if primary and primary.school == unit_school:
                potential_lecturers.append(lec)
        if potential_lecturers:
            chosen = random.choice(potential_lecturers)
            unit.qualified_lecturers.create(lecturer=chosen)
            assignments += 1
            print(f"  Assigned {unit.code} to {chosen.user.email}")
        else:
            print(f"  No lecturer found for unit {unit.code} in school {unit_school.name}")
else:
    print("All units already have at least one lecturer.")

print(f"✓ {assignments} total lecturer-unit assignments after ensuring coverage\n")

print("🎉 Lecturer seeding completed successfully!\n")