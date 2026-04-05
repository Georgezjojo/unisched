# backend/scheduler_app/views/units.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from ..models import Unit, StudentUnit, Student, LecturerUnit, Department, Lecturer


class UnitStudentsView(APIView):
    """
    Return a list of students enrolled in a specific unit.
    Only accessible to:
      - Lecturers who teach the unit
      - HODs of the department containing the unit
      - Dean of the school containing the unit
      - University timetabler
      - Admin
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        unit = get_object_or_404(Unit, pk=pk)
        user = request.user

        # Permission check
        allowed = False

        # Admin and university timetabler can view any unit
        if user.role in ['admin', 'university_timetabler']:
            allowed = True

        # Dean: check if the unit's school matches the dean's school
        elif user.role == 'dean':
            school = user.dean_of.first()
            if school and unit.course.department.school == school:
                allowed = True

        # HOD: check if the unit's department matches the HOD's department
        elif user.role == 'hod':
            department = Department.objects.filter(hod=user).first()
            if department and unit.course.department == department:
                allowed = True

        # Lecturer: check if the lecturer teaches this unit
        elif user.role == 'lecturer':
            try:
                lecturer = Lecturer.objects.get(user=user)
                if LecturerUnit.objects.filter(lecturer=lecturer, unit=unit).exists():
                    allowed = True
            except Lecturer.DoesNotExist:
                pass

        if not allowed:
            return Response({'error': 'You do not have permission to view students for this unit.'},
                            status=403)

        # Fetch students
        student_units = StudentUnit.objects.filter(unit=unit).select_related('student', 'student__user')
        students = []
        for su in student_units:
            student = su.student
            students.append({
                'id': student.id,
                'name': student.user.get_full_name() or student.user.username,
                'registration_number': student.registration_number,
                'email': student.user.email,
            })
        return Response(students)