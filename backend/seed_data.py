import os
import django

if __name__ == '__main__':
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'timetable.settings')
    django.setup()

    from django.utils import timezone
    from scheduler_app.models import School, Department, Course

    # ==================== CREATE SCHOOLS ====================
    schools = [
        {'name': 'School of Pure and Applied Sciences', 'code': 'SCI'},
        {'name': 'School of Engineering', 'code': 'ENG'},
        {'name': 'School of Business', 'code': 'BUS'},
        {'name': 'School of Education and Social Sciences', 'code': 'SESS'},
        {'name': 'School of Agriculture', 'code': 'AGR'},
        {'name': 'School of Law', 'code': 'LAW'},
        {'name': 'School of Nursing', 'code': 'NUR'},
    ]

    print("Creating/verifying schools...")
    for s in schools:
        school_obj, created = School.objects.get_or_create(name=s['name'])
        if created:
            school_obj.code = s['code']
            school_obj.save()
            print(f"  Created school: {s['name']} ({s['code']})")
        else:
            if school_obj.code != s['code']:
                old_code = school_obj.code
                school_obj.code = s['code']
                school_obj.save()
                print(f"  Updated school '{s['name']}' code from {old_code} to {s['code']}")
            else:
                print(f"  School already exists: {s['name']} ({s['code']})")
    print("✓ Schools done.\n")

    # ==================== CREATE DEPARTMENTS ====================
    departments = [
        # School of Pure and Applied Sciences
        ('School of Pure and Applied Sciences', 'Biological Sciences', 'SCI_BIO'),
        ('School of Pure and Applied Sciences', 'Physical Sciences', 'SCI_PHY'),
        ('School of Pure and Applied Sciences', 'Mathematics, Computing and Information Technology', 'SCI_MCI'),
        # School of Engineering
        ('School of Engineering', 'Engineering', 'ENG_ENG'),
        # School of Business
        ('School of Business', 'Business and Economics', 'BUS_BEC'),
        # School of Education and Social Sciences
        ('School of Education and Social Sciences', 'Education', 'SESS_EDU'),
        ('School of Education and Social Sciences', 'Humanities', 'SESS_HUM'),
        # School of Agriculture
        ('School of Agriculture', 'Agricultural Resource Management', 'AGR_ARM'),
        ('School of Agriculture', 'Land and Water Resource Management', 'AGR_LWR'),
        ('School of Agriculture', 'Agricultural Education and Extension', 'AGR_AEE'),
        # School of Law
        ('School of Law', 'Commercial Law', 'LAW_COM'),
        ('School of Law', 'Private Law', 'LAW_PRI'),
        ('School of Law', 'Public Law', 'LAW_PUB'),
        # School of Nursing
        ('School of Nursing', 'Community Health', 'NUR_COH'),
    ]

    print("Creating/verifying departments...")
    for school_name, dept_name, code in departments:
        if len(code) > 10:
            print(f"⚠️ Code '{code}' is too long ({len(code)} chars) – skipping.")
            continue
        try:
            school = School.objects.get(name=school_name)
        except School.DoesNotExist:
            print(f"⚠️ School '{school_name}' not found – skipping department '{dept_name}'")
            continue
        obj, created = Department.objects.get_or_create(
            name=dept_name,
            school=school,
            defaults={'code': code}
        )
        if created:
            print(f"  Created: {dept_name} ({code})")
        else:
            if obj.code != code:
                print(f"  ⚠️ Department '{dept_name}' already exists with code '{obj.code}' (expected '{code}') – not updated.")
            else:
                print(f"  Already exists: {dept_name}")
    print("✓ Departments done.\n")

    # ==================== CREATE COURSES ====================
    courses = {
        # Physical Sciences
        'Physical Sciences': [
            ('BSc Physics', 'BPHY'),
            ('BSc Chemistry', 'BCHE'),
            ('BSc Industrial Chemistry', 'BICH'),
        ],
        # Mathematics, Computing and Information Technology
        'Mathematics, Computing and Information Technology': [
            ('BSc Information Technology', 'BIT'),
            ('BSc Business with Information Technology', 'BBIT'),
            ('BSc Computer Science', 'BCSC'),
        ],
        # Engineering
        'Engineering': [
            ('BSc Civil Engineering', 'BCVE'),
            ('BSc Electrical Engineering', 'BELE'),
            ('BSc Mechanical Engineering', 'BMEE'),
        ],
        # Business and Economics
        'Business and Economics': [
            ('Bachelor of Business Administration', 'BBBA'),
            ('BSc Accounting', 'BACC'),
            ('BSc Finance', 'BFIN'),
        ],
        # Education
        'Education': [
            ('Bachelor of Education Arts', 'BEDA'),
            ('Bachelor of Education Science', 'BEDS'),
            ('Bachelor of Education Early Childhood', 'BEEC'),
        ],
        # Humanities
        'Humanities': [
            ('BA Sociology', 'BSOC'),
            ('BA Psychology', 'BPSY'),
            ('BA History', 'BHIS'),
        ],
        # Agricultural Resource Management
        'Agricultural Resource Management': [
            ('BSc Agriculture', 'BAGR'),
            ('BSc Agribusiness Management', 'BAGB'),
            ('BSc Crop Science', 'BCRP'),
        ],
        # Land and Water Resource Management
        'Land and Water Resource Management': [
            ('BSc Land Resource Management', 'BLRM'),
            ('BSc Soil Science', 'BSOS'),
            ('BSc Hydrology', 'BHYD'),
        ],
        # Agricultural Education and Extension
        'Agricultural Education and Extension': [
            ('BSc Agricultural Education', 'BAGE'),
            ('BSc Agricultural Extension', 'BAEX'),
            ('BSc Rural Development', 'BRDV'),
        ],
        # Commercial Law
        'Commercial Law': [
            ('Bachelor of Laws', 'LLB_COM'),
        ],
        # Private Law
        'Private Law': [
            ('Bachelor of Laws', 'LLB_PRI'),
        ],
        # Public Law
        'Public Law': [
            ('Bachelor of Laws', 'LLB_PUB'),
        ],
        # Community Health
        'Community Health': [
            ('BSc Nursing', 'BNSG'),
            ('BSc Community Health', 'BCMH'),
            ('BSc Public Health', 'BPBH'),
        ],
    }

    print("Creating/verifying courses...")
    for dept_name, course_list in courses.items():
        try:
            department = Department.objects.get(name=dept_name)
            for course_name, course_code in course_list:
                obj, created = Course.objects.update_or_create(
                    code=course_code,   # unique lookup
                    defaults={
                        'name': course_name,
                        'department': department,
                        'level': '1',    # default level for all courses
                    }
                )
                if created:
                    print(f"  Created: {course_name} ({course_code})")
                else:
                    print(f"  Already exists (updated if needed): {course_name}")
        except Department.DoesNotExist:
            print(f"⚠️ Department '{dept_name}' not found – skipping its courses.")
    print("✓ Courses done.")