#!/usr/bin/env python
from django.utils import timezone
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "timetable.settings")
django.setup()

from django.contrib.auth import get_user_model
from scheduler_app.models import School, Department, Lecturer, LecturerDepartment

User = get_user_model()

# ======================================================
# DEAN DATA – one dean per school
# Format: (school_name, first_name, last_name, email, phone, password, title)
# ======================================================
deans_data = [
    ("School of Pure and Applied Sciences", "Esther", "Sangare", "nextjojo2041@gmail.com", "0140363291", "esther@417", "Dr."),
    ("School of Engineering", "Jane", "Wambui", "dean.eng@embu.ac.ke", "0723456789", "dean123", "Prof."),
    ("School of Business", "Peter", "Mwangi", "dean.bus@embu.ac.ke", "0734567890", "dean123", "Dr."),
    ("School of Education and Social Sciences", "Grace", "Atieno", "dean.educ@embu.ac.ke", "0745678901", "dean123", "Dr."),
    ("School of Agriculture", "James", "Kariuki", "dean.agr@embu.ac.ke", "0756789012", "dean123", "Prof."),
    ("School of Law", "Mary", "Nyambura", "dean.law@embu.ac.ke", "0767890123", "dean123", "Prof."),
    ("School of Nursing", "Esther", "Wanjiru", "dean.nur@embu.ac.ke", "0778901234", "dean123", "Dr."),
]

# ======================================================
# HOD DATA – one HOD per department
# Format: (department_name, school_name, first_name, last_name, email, phone, password, title, specialization)
# ======================================================
hods_data = [
    ("Mathematics, Computing and Information Technology", "School of Pure and Applied Sciences", "Caroline", "Muli", "lovelenecaroh@gmail.com", "0112963245", "caro@123", "Dr.", "Computer Science"),
    ("Physical Sciences", "School of Pure and Applied Sciences", "David", "Kimathi", "hod.phy@embu.ac.ke", "0711111111", "hod123", "Prof.", "Physics"),
    ("Biological Sciences", "School of Pure and Applied Sciences", "Samuel", "Omondi", "hod.bio@embu.ac.ke", "0733333333", "hod123", "Prof.", "Biology"),
    ("Engineering", "School of Engineering", "Charles", "Mburu", "hod.eng@embu.ac.ke", "0744444444", "hod123", "Prof.", "Mechanical Engineering"),
    ("Business and Economics", "School of Business", "Faith", "Kavila", "hod.bus@embu.ac.ke", "0755555555", "hod123", "Dr.", "Economics"),
    ("Education", "School of Education and Social Sciences", "Peter", "Ndirangu", "hod.edu@embu.ac.ke", "0766666666", "hod123", "Prof.", "Educational Management"),
    ("Humanities", "School of Education and Social Sciences", "Lucy", "Wanjiku", "hod.hum@embu.ac.ke", "0777777777", "hod123", "Dr.", "History"),
    ("Agricultural Resource Management", "School of Agriculture", "Joseph", "Kiprop", "hod.agr@embu.ac.ke", "0788888888", "hod123", "Prof.", "Agronomy"),
    ("Land and Water Resource Management", "School of Agriculture", "Nancy", "Chepkoech", "hod.lwr@embu.ac.ke", "0799999999", "hod123", "Dr.", "Hydrology"),
    ("Agricultural Education and Extension", "School of Agriculture", "William", "Kipchumba", "hod.aee@embu.ac.ke", "0710101010", "hod123", "Prof.", "Extension"),
    ("Commercial Law", "School of Law", "Mercy", "Achieng", "hod.comlaw@embu.ac.ke", "0720202020", "hod123", "Dr.", "Commercial Law"),
    ("Private Law", "School of Law", "George", "Mbugua", "hod.prvlaw@embu.ac.ke", "0730303030", "hod123", "Prof.", "Private Law"),
    ("Public Law", "School of Law", "Beatrice", "Wambui", "hod.publaw@embu.ac.ke", "0740404040", "hod123", "Dr.", "Public Law"),
    ("Community Health", "School of Nursing", "Lydia", "Mutua", "hod.nur@embu.ac.ke", "0750505050", "hod123", "Prof.", "Public Health"),
]

# ======================================================
# FUNCTIONS
# ======================================================
def create_or_update_user(email, first_name, last_name, phone, password, role):
    user, created = User.objects.get_or_create(
        email=email,
        defaults={
            "username": email,
            "first_name": first_name,
            "last_name": last_name,
            "phone_number": phone,
            "role": role,
            "is_active": True,
        }
    )
    if not created:
        user.first_name = first_name
        user.last_name = last_name
        user.phone_number = phone
        user.role = role
        user.save()
        print(f"  ↻ Updated user: {email}")
    else:
        user.set_password(password)
        user.save()
        print(f"  ✅ Created user: {email}")
    return user

def create_lecturer_profile(user, title, specialization, max_weekly_hours=20):
    lecturer, created = Lecturer.objects.get_or_create(
        user=user,
        defaults={
            "title": title,
            "specialization": specialization,
            "max_weekly_hours": max_weekly_hours,
        }
    )
    if created:
        print(f"    ➕ Created lecturer profile for {user.email}")
    else:
        lecturer.title = title
        lecturer.specialization = specialization
        lecturer.max_weekly_hours = max_weekly_hours
        lecturer.save()
        print(f"    ↻ Updated lecturer profile for {user.email}")
    return lecturer

def assign_department_hod(department, hod_user):
    if department.hod != hod_user:
        department.hod = hod_user
        department.save()
        print(f"    🏢 Assigned {hod_user.email} as HOD of {department.name}")

    try:
        lecturer = Lecturer.objects.get(user=hod_user)
    except Lecturer.DoesNotExist:
        lecturer = create_lecturer_profile(hod_user, "Dr.", "General")

    existing_assignments = lecturer.department_assignments.filter(department=department)
    if not existing_assignments.exists():
        is_primary = not lecturer.department_assignments.exists()
        LecturerDepartment.objects.create(
            lecturer=lecturer,
            department=department,
            is_primary=is_primary
        )
        print(f"    🔗 Added {hod_user.email} to department {department.name} (primary={is_primary})")
    else:
        print(f"    ℹ️ {hod_user.email} already in department {department.name}")

def assign_school_dean(school, dean_user):
    if school.dean != dean_user:
        school.dean = dean_user
        school.save()
        print(f"  🏫 Assigned {dean_user.email} as Dean of {school.name}")
    else:
        print(f"  ℹ️ {dean_user.email} already Dean of {school.name}")

def assign_department_to_dean(dean_user, school):
    department = Department.objects.filter(school=school).first()
    if not department:
        print(f"    ⚠️ No department found in school '{school.name}' for dean {dean_user.email}")
        return None

    lecturer = create_lecturer_profile(dean_user, "Prof.", "Dean", max_weekly_hours=12)

    existing_assignments = lecturer.department_assignments.filter(department=department)
    if not existing_assignments.exists():
        is_primary = not lecturer.department_assignments.exists()
        LecturerDepartment.objects.create(
            lecturer=lecturer,
            department=department,
            is_primary=is_primary
        )
        print(f"    🔗 Added dean {dean_user.email} to department {department.name} (primary={is_primary})")
    else:
        print(f"    ℹ️ Dean {dean_user.email} already in department {department.name}")

    return lecturer

# ======================================================
# MAIN EXECUTION
# ======================================================
print("\n🚀 Seeding HODs and Deans...\n")

# --- Deans ---
print("📌 Processing deans...")
for school_name, first, last, email, phone, password, title in deans_data:
    try:
        school = School.objects.get(name=school_name)
    except School.DoesNotExist:
        print(f"⚠️ School '{school_name}' not found – skipping.")
        continue

    user = create_or_update_user(email, first, last, phone, password, role='dean')
    assign_school_dean(school, user)
    assign_department_to_dean(user, school)

# --- HODs ---
print("\n📌 Processing HODs...")
for dept_name, school_name, first, last, email, phone, password, title, specialization in hods_data:
    try:
        school = School.objects.get(name=school_name)
    except School.DoesNotExist:
        print(f"⚠️ School '{school_name}' not found – skipping HOD for {dept_name}.")
        continue

    try:
        department = Department.objects.get(name=dept_name, school=school)
    except Department.DoesNotExist:
        print(f"⚠️ Department '{dept_name}' in school '{school.name}' not found – skipping HOD.")
        continue

    user = create_or_update_user(email, first, last, phone, password, role='hod')
    lecturer = create_lecturer_profile(user, title, specialization, max_weekly_hours=10)
    assign_department_hod(department, user)

print("\n🎉 HOD and Dean seeding completed successfully!\n")