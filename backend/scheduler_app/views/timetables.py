# backend/scheduler_app/views/timetables.py

import io
import json
import logging
from datetime import datetime, timedelta

import django_filters
import openpyxl
from django.conf import settings
from django.core.mail import send_mail
from django.db.models import Q, Prefetch
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ..ai_scheduler.constraint_solver import ConstraintSolver
from ..ai_scheduler.genetic_algorithm import GeneticAlgorithmScheduler
from ..models import *
from ..serializers import *
from .permissions import *

logger = logging.getLogger(__name__)


# ========== FRONTEND VIEW ==========
class TimetableFrontendView(APIView):
    """Renders the view_timetable.html template for a given timetable."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        timetable = get_object_or_404(Timetable, pk=pk)
        return render(request, 'view_timetable.html', {'timetable': timetable})


# ========== API FILTERS ==========
class TimetableFilter(django_filters.FilterSet):
    school = django_filters.UUIDFilter(field_name='school__school_id')
    semester = django_filters.NumberFilter()
    academic_year = django_filters.CharFilter(lookup_expr='icontains')
    status = django_filters.CharFilter()

    class Meta:
        model = Timetable
        fields = ['school', 'semester', 'academic_year', 'status']


# ========== TIMETABLE CRUD ==========
class TimetableListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, CanViewTimetable]
    serializer_class = TimetableSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = TimetableFilter

    def get_queryset(self):
        user = self.request.user
        school = None

        if user.role == 'student':
            try:
                student = Student.objects.select_related('course__department__school').get(user=user)
                school = student.course.department.school
            except Student.DoesNotExist:
                return Timetable.objects.none()
        elif user.role == 'lecturer':
            try:
                lecturer = Lecturer.objects.select_related('user').get(user=user)
                primary = lecturer.primary_department()
                if primary:
                    school = primary.school
                else:
                    first_dept = lecturer.departments.first()
                    if first_dept:
                        school = first_dept.school
            except Lecturer.DoesNotExist:
                return Timetable.objects.none()
        elif user.role == 'hod':
            department = Department.objects.filter(hod=user).select_related('school').first()
            if department:
                school = department.school
            else:
                return Timetable.objects.none()
        elif user.role == 'dean':
            school = user.dean_of.first()
            if not school:
                return Timetable.objects.none()
        elif user.role == 'university_timetabler':
            return Timetable.objects.all().select_related('school', 'generated_by').order_by('-generated_at')

        if school:
            return Timetable.objects.filter(school=school).select_related('school', 'generated_by').order_by('-generated_at')
        if user.role == 'admin':
            return Timetable.objects.all().select_related('school', 'generated_by').order_by('-generated_at')
        return Timetable.objects.none()


class TimetableCreateView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    serializer_class = TimetableSerializer

    def perform_create(self, serializer):
        serializer.save(generated_by=self.request.user)


class TimetableDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, CanViewTimetable]
    queryset = Timetable.objects.all().select_related('school', 'generated_by')
    serializer_class = TimetableSerializer
    lookup_field = 'timetable_id'
    lookup_url_kwarg = 'pk'


class TimetableUpdateView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    queryset = Timetable.objects.all()
    serializer_class = TimetableSerializer
    lookup_field = 'timetable_id'
    lookup_url_kwarg = 'pk'


class TimetableDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = Timetable.objects.all()
    serializer_class = TimetableSerializer
    lookup_field = 'timetable_id'
    lookup_url_kwarg = 'pk'


# ========== PUBLISH / APPROVE ==========
class TimetablePublishView(APIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            if timetable.status != 'generated':
                return Response({
                    'success': False,
                    'message': f'Timetable is already {timetable.status}'
                }, status=status.HTTP_400_BAD_REQUEST)

            timetable.status = 'published'
            timetable.published_at = timezone.now()
            timetable.save()

            self.send_publish_notifications(timetable)
            self.send_publish_emails(timetable)

            return Response({
                'success': True,
                'message': 'Timetable published successfully'
            })
        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=status.HTTP_404_NOT_FOUND)

    def send_publish_notifications(self, timetable):
        slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'lecturer__user')
        unit_ids = slots.values_list('unit_id', flat=True).distinct()
        units = Unit.objects.filter(unit_id__in=unit_ids)

        for unit in units:
            student_units = StudentUnit.objects.filter(unit=unit).select_related('student__user')
            for student_unit in student_units:
                Notification.objects.create(
                    user=student_unit.student.user,
                    notification_type='timetable_update',
                    channel='all',
                    title='New Timetable Published',
                    message=f'A new timetable has been published for {timetable.name}. Please check your schedule.',
                    data={'timetable_id': str(timetable.timetable_id)},
                    scheduled_for=timezone.now()
                )

            unit_slots = slots.filter(unit=unit)
            lecturer_ids = unit_slots.values_list('lecturer_id', flat=True).distinct()
            for lecturer_id in lecturer_ids:
                try:
                    lecturer = Lecturer.objects.select_related('user').get(lecturer_id=lecturer_id)
                    Notification.objects.create(
                        user=lecturer.user,
                        notification_type='timetable_update',
                        channel='all',
                        title='New Timetable Published',
                        message='A new timetable has been published. You have classes scheduled.',
                        data={'timetable_id': str(timetable.timetable_id)},
                        scheduled_for=timezone.now()
                    )
                except Lecturer.DoesNotExist:
                    continue

    def send_publish_emails(self, timetable):
        slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'lecturer__user')
        unit_ids = slots.values_list('unit_id', flat=True).distinct()
        units = Unit.objects.filter(unit_id__in=unit_ids)

        student_emails = set()
        for unit in units:
            student_units = StudentUnit.objects.filter(unit=unit).select_related('student__user')
            for student_unit in student_units:
                if student_unit.student.user.email:
                    student_emails.add(student_unit.student.user.email)

        lecturer_emails = set()
        for slot in slots:
            if slot.lecturer.user.email:
                lecturer_emails.add(slot.lecturer.user.email)

        subject = f"New Timetable Published: {timetable.name}"
        message = f"""
Dear Student/Lecturer,

A new timetable has been published for {timetable.name} ({timetable.academic_year}, Semester {timetable.semester}).

Please log in to the system to view your updated schedule.

Best regards,
University Timetable System
        """

        if student_emails:
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                list(student_emails),
                fail_silently=True,
            )
        if lecturer_emails:
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                list(lecturer_emails),
                fail_silently=True,
            )


class TimetableApproveView(APIView):
    """Approve a generated timetable (intermediate step before publication)."""
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            if timetable.status not in ['generated', 'draft']:
                return Response({
                    'success': False,
                    'message': f'Timetable cannot be approved (current status: {timetable.status})'
                }, status=status.HTTP_400_BAD_REQUEST)

            timetable.status = 'approved'
            timetable.approved_at = timezone.now()
            timetable.approved_by = request.user
            timetable.save()

            return Response({
                'success': True,
                'message': 'Timetable approved successfully'
            })
        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=status.HTTP_404_NOT_FOUND)


# ========== TIMETABLE SLOTS ==========
class TimetableSlotListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, CanViewTimetable]
    serializer_class = TimetableSlotSerializer

    def get_queryset(self):
        timetable_id = self.request.query_params.get('timetable_id')
        if timetable_id:
            return TimetableSlot.objects.filter(timetable__timetable_id=timetable_id).select_related(
                'unit', 'lecturer', 'venue', 'timetable'
            ).order_by('week_number', 'day', 'time_slot')
        return TimetableSlot.objects.all().select_related(
            'unit', 'lecturer', 'venue', 'timetable'
        ).order_by('week_number', 'day', 'time_slot')


class TimetableSlotCreateView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    serializer_class = TimetableSlotSerializer


class TimetableSlotDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, CanViewTimetable]
    queryset = TimetableSlot.objects.all().select_related('unit', 'lecturer', 'venue', 'timetable')
    serializer_class = TimetableSlotSerializer
    lookup_field = 'slot_id'
    lookup_url_kwarg = 'pk'

    def retrieve(self, request, *args, **kwargs):
        try:
            return super().retrieve(request, *args, **kwargs)
        except TimetableSlot.DoesNotExist:
            return Response(
                {'detail': 'Timetable slot not found', 'slot_id': kwargs.get('pk')},
                status=status.HTTP_404_NOT_FOUND
            )


class TimetableSlotUpdateView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    queryset = TimetableSlot.objects.all()
    serializer_class = TimetableSlotSerializer
    lookup_field = 'slot_id'
    lookup_url_kwarg = 'pk'


class TimetableSlotDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]
    queryset = TimetableSlot.objects.all()
    serializer_class = TimetableSlotSerializer
    lookup_field = 'slot_id'
    lookup_url_kwarg = 'pk'


# ========== HELPER ==========
def get_latest_timetable_for_school(school, include_generated=True):
    """
    Get the latest timetable for a school.
    By default includes 'published' and 'generated' statuses.
    Returns None if none found.
    """
    statuses = ['published']
    if include_generated:
        statuses.append('generated')
    return Timetable.objects.filter(
        school=school,
        status__in=statuses
    ).order_by('-generated_at').first()


# ========== ROLE-SPECIFIC TIMETABLES ==========
class StudentTimetableView(APIView):
    """Returns timetable slots for the logged-in student."""
    permission_classes = [IsAuthenticated, IsStudent]

    def get(self, request):
        try:
            student = Student.objects.select_related('course__department__school').get(user=request.user)
        except Student.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Student profile not found'
            }, status=status.HTTP_404_NOT_FOUND)

        student_units = StudentUnit.objects.filter(
            student=student,
            unit__semester=student.current_semester
        ).select_related('unit')
        unit_ids = [su.unit.unit_id for su in student_units]

        timetable = Timetable.objects.filter(
            school=student.course.department.school,
            status__in=['published', 'generated'],
            semester=student.current_semester
        ).order_by('-generated_at').first()

        if not timetable:
            return Response({
                'success': True,
                'timetable': None,
                'slots': []
            })

        slots = TimetableSlot.objects.filter(
            timetable=timetable,
            unit__unit_id__in=unit_ids
        ).select_related('unit', 'lecturer', 'venue')

        serializer = TimetableSlotSerializer(slots, many=True)

        slots_by_day = {}
        for slot in serializer.data:
            day = slot['day']
            if day not in slots_by_day:
                slots_by_day[day] = []
            slots_by_day[day].append(slot)

        return Response({
            'success': True,
            'timetable': {
                'id': str(timetable.timetable_id),
                'name': timetable.name,
                'semester': timetable.semester,
                'academic_year': timetable.academic_year,
                'generated_at': timetable.generated_at,
                'slots_by_day': slots_by_day
            },
            'slots': serializer.data
        })


class LecturerTimetableView(APIView):
    """Returns timetable slots for the logged-in lecturer."""
    permission_classes = [IsAuthenticated, IsLecturer]

    def get(self, request):
        try:
            lecturer = Lecturer.objects.select_related('user').get(user=request.user)
        except Lecturer.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Lecturer profile not found'
            }, status=status.HTTP_404_NOT_FOUND)

        primary = lecturer.primary_department()
        if primary:
            school = primary.school
        else:
            first_dept = lecturer.departments.first()
            if first_dept:
                school = first_dept.school
            else:
                return Response({
                    'success': False,
                    'message': 'Lecturer not assigned to any department'
                }, status=status.HTTP_404_NOT_FOUND)

        timetable = Timetable.objects.filter(
            school=school,
            status__in=['published', 'generated']
        ).order_by('-generated_at').first()

        if not timetable:
            return Response({
                'success': True,
                'timetable': None,
                'slots': []
            })

        slots = TimetableSlot.objects.filter(
            timetable=timetable,
            lecturer=lecturer
        ).select_related('unit', 'venue')

        serializer = TimetableSlotSerializer(slots, many=True)

        slots_by_week = {}
        for slot in serializer.data:
            week = slot['week_number']
            if week not in slots_by_week:
                slots_by_week[week] = {}
            day = slot['day']
            if day not in slots_by_week[week]:
                slots_by_week[week][day] = []
            slots_by_week[week][day].append(slot)

        return Response({
            'success': True,
            'timetable': {
                'id': str(timetable.timetable_id),
                'name': timetable.name,
                'semester': timetable.semester,
                'academic_year': timetable.academic_year,
                'slots_by_week': slots_by_week
            },
            'slots': serializer.data
        })


# ========== DEPARTMENT TIMETABLE (for HOD/dean) ==========
class DepartmentTimetableWeekView(APIView):
    """
    Returns timetable slots for a specific department for a given week.
    Always returns 200 OK with a list (empty if no timetable/slots).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, department_id):
        week = request.query_params.get('week')
        if not week:
            return Response([], status=status.HTTP_200_OK)

        try:
            department = Department.objects.get(id=department_id)
        except Department.DoesNotExist:
            return Response([], status=status.HTTP_200_OK)

        timetable = get_latest_timetable_for_school(department.school, include_generated=True)
        if not timetable:
            return Response([])

        unit_ids = Unit.objects.filter(course__department=department).values_list('unit_id', flat=True)
        if not unit_ids:
            return Response([])

        slots = TimetableSlot.objects.filter(
            timetable=timetable,
            unit__unit_id__in=unit_ids,
            week_number=week
        ).select_related('unit', 'lecturer', 'venue')

        data = []
        for slot in slots:
            data.append({
                'slot_id': str(slot.slot_id),
                'day': slot.day,
                'time_slot': slot.time_slot,
                'week_number': slot.week_number,
                'unit_code': slot.unit.code,
                'unit_name': slot.unit.name,
                'venue_name': slot.venue.name,
                'lecturer_name': slot.lecturer.user.get_full_name() if slot.lecturer.user else 'Staff',
                'topic': slot.topic,
                'is_cat': slot.is_cat,
                'is_exam': slot.is_exam,
            })

        return Response(data)


class DepartmentTimetableExportPDFView(APIView):
    """Export department timetable as PDF (week view)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, department_id):
        week = request.query_params.get('week')
        if not week:
            return Response({'success': False, 'message': 'Week parameter is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            department = Department.objects.get(id=department_id)
        except Department.DoesNotExist:
            return Response({'success': False, 'message': 'Department not found'}, status=status.HTTP_404_NOT_FOUND)

        timetable = get_latest_timetable_for_school(department.school, include_generated=True)
        if not timetable:
            return Response({'success': False, 'message': 'No timetable found for this school'}, status=status.HTTP_404_NOT_FOUND)

        unit_ids = Unit.objects.filter(course__department=department).values_list('unit_id', flat=True)
        slots = TimetableSlot.objects.filter(
            timetable=timetable,
            unit__unit_id__in=unit_ids,
            week_number=week
        ).select_related('unit', 'lecturer', 'venue')

        if not slots.exists():
            return Response({'success': False, 'message': 'No slots for this week'}, status=status.HTTP_404_NOT_FOUND)

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter),
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=18)

        elements = []
        styles = getSampleStyleSheet()
        title_style = styles['Title']
        title = Paragraph(f"Department Timetable: {department.name} (Week {week})", title_style)
        elements.append(title)
        elements.append(Spacer(1, 12))

        times = [f"{h}:00" for h in range(8, 18)]
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        day_index = {day: i for i, day in enumerate(days)}

        table_data = [['Time'] + days]
        for time in times:
            row = [time] + [''] * len(days)
            table_data.append(row)

        for slot in slots:
            day_name = slot.day.capitalize()
            if day_name in day_index:
                col = day_index[day_name] + 1
                hour = int(slot.time_slot.split('-')[0].split(':')[0])
                row_idx = hour - 8 + 1
                if 0 <= row_idx < len(table_data):
                    cell_content = f"{slot.unit.code}\n{slot.venue.name}\n{slot.lecturer.user.get_full_name()}"
                    table_data[row_idx][col] = cell_content

        table = Table(table_data, colWidths=[1.2*inch] + [1.2*inch]*len(days))
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        elements.append(table)

        doc.build(elements)
        buffer.seek(0)

        response = FileResponse(buffer, as_attachment=True, filename=f"department_{department.code}_week{week}.pdf")
        response['Cache-Control'] = 'private, max-age=60'
        return response


class DepartmentTimetableExportExcelView(APIView):
    """Export department timetable as Excel (week view)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, department_id):
        week = request.query_params.get('week')
        if not week:
            return Response({'success': False, 'message': 'Week parameter is required'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            department = Department.objects.get(id=department_id)
        except Department.DoesNotExist:
            return Response({'success': False, 'message': 'Department not found'}, status=status.HTTP_404_NOT_FOUND)

        timetable = get_latest_timetable_for_school(department.school, include_generated=True)
        if not timetable:
            return Response({'success': False, 'message': 'No timetable found for this school'}, status=status.HTTP_404_NOT_FOUND)

        unit_ids = Unit.objects.filter(course__department=department).values_list('unit_id', flat=True)
        slots = TimetableSlot.objects.filter(
            timetable=timetable,
            unit__unit_id__in=unit_ids,
            week_number=week
        ).select_related('unit', 'lecturer', 'venue')

        if not slots.exists():
            return Response({'success': False, 'message': 'No slots for this week'}, status=status.HTTP_404_NOT_FOUND)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"Department {department.code} Week {week}"

        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        times = [f"{h}:00" for h in range(8, 18)]

        ws.cell(row=1, column=1, value="Time")
        for col, day in enumerate(days, start=2):
            cell = ws.cell(row=1, column=col, value=day)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')

        for row_idx, time in enumerate(times, start=2):
            ws.cell(row=row_idx, column=1, value=time).alignment = Alignment(horizontal='center')
            for col_idx, day in enumerate(days, start=2):
                ws.cell(row=row_idx, column=col_idx, value="")

        day_index = {day: i+2 for i, day in enumerate(days)}
        for slot in slots:
            day_name = slot.day.capitalize()
            if day_name in day_index:
                col = day_index[day_name]
                hour = int(slot.time_slot.split('-')[0].split(':')[0])
                row = hour - 8 + 2
                cell = ws.cell(row=row, column=col)
                cell.value = f"{slot.unit.code}\n{slot.venue.name}\n{slot.lecturer.user.get_full_name()}"
                cell.alignment = Alignment(horizontal='center', vertical='top', wrap_text=True)

        for col in ws.columns:
            max_length = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except:
                    pass
            adjusted_width = min(max_length + 2, 30)
            ws.column_dimensions[col_letter].width = adjusted_width

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        response = FileResponse(buffer, as_attachment=True, filename=f"department_{department.code}_week{week}.xlsx")
        response['Cache-Control'] = 'private, max-age=60'
        return response


class HODDepartmentTimetableView(APIView):
    """Returns timetable slots for the HOD's department (used in HOD dashboard)."""
    permission_classes = [IsAuthenticated, IsHOD]

    def get(self, request):
        try:
            department = Department.objects.get(hod=request.user)
        except Department.DoesNotExist:
            return Response([])

        timetable = get_latest_timetable_for_school(department.school, include_generated=True)
        if not timetable:
            return Response([])

        unit_ids = Unit.objects.filter(course__department=department).values_list('unit_id', flat=True)
        if not unit_ids:
            return Response([])

        slots = TimetableSlot.objects.filter(
            timetable=timetable,
            unit__unit_id__in=unit_ids
        ).select_related('unit', 'lecturer', 'venue')

        data = []
        for slot in slots:
            data.append({
                'slot_id': str(slot.slot_id),
                'day': slot.day,
                'time_slot': slot.time_slot,
                'week_number': slot.week_number,
                'unit_code': slot.unit.code,
                'unit_name': slot.unit.name,
                'venue_name': slot.venue.name,
                'lecturer_name': slot.lecturer.user.get_full_name() if slot.lecturer.user else 'Staff',
                'topic': slot.topic,
                'is_cat': slot.is_cat,
                'is_exam': slot.is_exam,
            })

        return Response(data)


class DeanSchoolTimetableView(APIView):
    """Returns timetable slots for the dean's school (used in dean dashboard)."""
    permission_classes = [IsAuthenticated, IsDean]

    def get(self, request):
        try:
            school = School.objects.get(dean=request.user)
        except School.DoesNotExist:
            return Response([])

        timetable = get_latest_timetable_for_school(school, include_generated=True)
        if not timetable:
            return Response([])

        slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'venue')

        data = []
        for slot in slots:
            data.append({
                'slot_id': str(slot.slot_id),
                'day': slot.day,
                'time_slot': slot.time_slot,
                'week_number': slot.week_number,
                'unit_code': slot.unit.code,
                'unit_name': slot.unit.name,
                'venue_name': slot.venue.name,
                'lecturer_name': slot.lecturer.user.get_full_name() if slot.lecturer.user else 'Staff',
                'topic': slot.topic,
                'is_cat': slot.is_cat,
                'is_exam': slot.is_exam,
            })

        return Response(data)


# ========== EXPORT (PDF / EXCEL) ==========
class ExportTimetableAsPDFView(APIView):
    permission_classes = [IsAuthenticated, CanViewTimetable]

    def get(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'venue')

            if not slots.exists():
                return Response({'success': False, 'message': 'No slots found for this timetable'}, status=status.HTTP_404_NOT_FOUND)

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=landscape(letter),
                                    rightMargin=72, leftMargin=72,
                                    topMargin=72, bottomMargin=18)

            elements = []
            styles = getSampleStyleSheet()
            title_style = styles['Title']
            title = Paragraph(f"Timetable: {timetable.name}", title_style)
            elements.append(title)
            elements.append(Spacer(1, 12))

            times = [f"{h}:00" for h in range(8, 18)]
            days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
            day_index = {day: i for i, day in enumerate(days)}

            table_data = [['Time'] + days]
            for time in times:
                row = [time] + [''] * len(days)
                table_data.append(row)

            for slot in slots:
                day_name = slot.day.capitalize()
                if day_name in day_index:
                    col = day_index[day_name] + 1
                    hour = int(slot.time_slot.split('-')[0].split(':')[0])
                    row_idx = hour - 8 + 1
                    if 0 <= row_idx < len(table_data):
                        cell_content = f"{slot.unit.code}\n{slot.venue.name}\n{slot.lecturer.user.get_full_name()}"
                        table_data[row_idx][col] = cell_content

            table = Table(table_data, colWidths=[1.2*inch] + [1.2*inch]*len(days))
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ]))
            elements.append(table)

            doc.build(elements)
            buffer.seek(0)

            response = FileResponse(buffer, as_attachment=True, filename=f"timetable_{timetable.timetable_id}.pdf")
            response['Cache-Control'] = 'private, max-age=60'
            return response

        except Timetable.DoesNotExist:
            return Response({'success': False, 'message': 'Timetable not found'}, status=status.HTTP_404_NOT_FOUND)


class ExportTimetableAsExcelView(APIView):
    permission_classes = [IsAuthenticated, CanViewTimetable]

    def get(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'venue')

            if not slots.exists():
                return Response({'success': False, 'message': 'No slots found for this timetable'}, status=status.HTTP_404_NOT_FOUND)

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Timetable"

            days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
            times = [f"{h}:00" for h in range(8, 18)]

            ws.cell(row=1, column=1, value="Time")
            for col, day in enumerate(days, start=2):
                cell = ws.cell(row=1, column=col, value=day)
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal='center')

            for row_idx, time in enumerate(times, start=2):
                ws.cell(row=row_idx, column=1, value=time).alignment = Alignment(horizontal='center')
                for col_idx, day in enumerate(days, start=2):
                    ws.cell(row=row_idx, column=col_idx, value="")

            day_index = {day: i+2 for i, day in enumerate(days)}
            for slot in slots:
                day_name = slot.day.capitalize()
                if day_name in day_index:
                    col = day_index[day_name]
                    hour = int(slot.time_slot.split('-')[0].split(':')[0])
                    row = hour - 8 + 2
                    cell = ws.cell(row=row, column=col)
                    cell.value = f"{slot.unit.code}\n{slot.venue.name}\n{slot.lecturer.user.get_full_name()}"
                    cell.alignment = Alignment(horizontal='center', vertical='top', wrap_text=True)

            for col in ws.columns:
                max_length = 0
                col_letter = col[0].column_letter
                for cell in col:
                    try:
                        if cell.value:
                            max_length = max(max_length, len(str(cell.value)))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 30)
                ws.column_dimensions[col_letter].width = adjusted_width

            buffer = io.BytesIO()
            wb.save(buffer)
            buffer.seek(0)

            response = FileResponse(buffer, as_attachment=True, filename=f"timetable_{timetable.timetable_id}.xlsx")
            response['Cache-Control'] = 'private, max-age=60'
            return response

        except Timetable.DoesNotExist:
            return Response({'success': False, 'message': 'Timetable not found'}, status=status.HTTP_404_NOT_FOUND)


class DownloadUniversityTimetableView(APIView):
    """Download all published timetables for the whole university."""
    permission_classes = [IsAuthenticated, CanViewTimetable]

    def get(self, request, format):
        if request.user.role not in ['university_timetabler', 'admin']:
            return Response({'success': False, 'message': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)

        timetables = Timetable.objects.filter(status='published').order_by('school__name', 'academic_year', 'semester')
        if not timetables.exists():
            return Response({'success': False, 'message': 'No published timetables found'}, status=status.HTTP_404_NOT_FOUND)

        if format == 'pdf':
            return self._generate_pdf(timetables)
        elif format == 'excel':
            return self._generate_excel(timetables)
        else:
            return Response({'success': False, 'message': 'Invalid format. Use "pdf" or "excel".'}, status=status.HTTP_400_BAD_REQUEST)

    def _generate_pdf(self, timetables):
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=landscape(letter),
                                rightMargin=72, leftMargin=72,
                                topMargin=72, bottomMargin=18)

        elements = []
        styles = getSampleStyleSheet()
        title_style = styles['Title']
        subtitle_style = styles['Heading2']

        for timetable in timetables:
            title = Paragraph(f"Timetable: {timetable.name}", title_style)
            elements.append(title)
            elements.append(Spacer(1, 6))
            subtitle = Paragraph(f"School: {timetable.school.name} | {timetable.academic_year}, Semester {timetable.semester}", subtitle_style)
            elements.append(subtitle)
            elements.append(Spacer(1, 12))

            slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'venue')

            if not slots.exists():
                no_slots = Paragraph("No slots found for this timetable.", styles['Normal'])
                elements.append(no_slots)
                elements.append(PageBreak())
                continue

            times = [f"{h}:00" for h in range(8, 18)]
            days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
            day_index = {day: i for i, day in enumerate(days)}

            table_data = [['Time'] + days]
            for time in times:
                row = [time] + [''] * len(days)
                table_data.append(row)

            for slot in slots:
                day_name = slot.day.capitalize()
                if day_name in day_index:
                    col = day_index[day_name] + 1
                    hour = int(slot.time_slot.split('-')[0].split(':')[0])
                    row_idx = hour - 8 + 1
                    if 0 <= row_idx < len(table_data):
                        cell_content = f"{slot.unit.code}\n{slot.venue.name}\n{slot.lecturer.user.get_full_name()}"
                        table_data[row_idx][col] = cell_content

            table = Table(table_data, colWidths=[1.2*inch] + [1.2*inch]*len(days))
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ]))
            elements.append(table)
            elements.append(PageBreak())

        doc.build(elements)
        buffer.seek(0)
        response = FileResponse(buffer, as_attachment=True, filename="university_timetables.pdf")
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def _generate_excel(self, timetables):
        wb = openpyxl.Workbook()
        wb.remove(wb.active)

        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        times = [f"{h}:00" for h in range(8, 18)]

        for timetable in timetables:
            sheet_name = f"{timetable.school.name[:20]} S{timetable.semester}"
            ws = wb.create_sheet(title=sheet_name[:31])

            ws.cell(row=1, column=1, value="Time")
            for col, day in enumerate(days, start=2):
                cell = ws.cell(row=1, column=col, value=day)
                cell.font = Font(bold=True)
                cell.alignment = Alignment(horizontal='center')

            for row_idx, time in enumerate(times, start=2):
                ws.cell(row=row_idx, column=1, value=time).alignment = Alignment(horizontal='center')
                for col_idx, day in enumerate(days, start=2):
                    ws.cell(row=row_idx, column=col_idx, value="")

            slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'venue')
            day_index = {day: i+2 for i, day in enumerate(days)}
            for slot in slots:
                day_name = slot.day.capitalize()
                if day_name in day_index:
                    col = day_index[day_name]
                    hour = int(slot.time_slot.split('-')[0].split(':')[0])
                    row = hour - 8 + 2
                    cell = ws.cell(row=row, column=col)
                    cell.value = f"{slot.unit.code}\n{slot.venue.name}\n{slot.lecturer.user.get_full_name()}"
                    cell.alignment = Alignment(horizontal='center', vertical='top', wrap_text=True)

            for col in ws.columns:
                max_length = 0
                col_letter = col[0].column_letter
                for cell in col:
                    try:
                        if cell.value:
                            max_length = max(max_length, len(str(cell.value)))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 30)
                ws.column_dimensions[col_letter].width = adjusted_width

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        response = FileResponse(buffer, as_attachment=True, filename="university_timetables.xlsx")
        response['Cache-Control'] = 'private, max-age=60'
        return response


# ========== CONFLICT MANAGEMENT ==========
class CheckConflictsView(APIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request):
        timetable_id = request.data.get('timetable_id')
        if not timetable_id:
            return Response({
                'success': False,
                'message': 'Timetable ID is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            timetable = Timetable.objects.get(timetable_id=timetable_id)
            slots = TimetableSlot.objects.filter(timetable=timetable).select_related('venue', 'lecturer', 'unit')
            conflicts = self.find_conflicts(slots)
            return Response({
                'success': True,
                'conflicts': conflicts,
                'total_conflicts': len(conflicts)
            })
        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=status.HTTP_404_NOT_FOUND)

    def find_conflicts(self, slots):
        conflicts = []
        venue_bookings = {}
        lecturer_bookings = {}

        for slot in slots:
            venue_key = (slot.venue, slot.day, slot.time_slot, slot.week_number)
            if venue_key in venue_bookings:
                conflicts.append({
                    'type': 'venue_conflict',
                    'message': f'Venue {slot.venue.name} double booked on {slot.day} {slot.time_slot} week {slot.week_number}',
                    'slot1': str(venue_bookings[venue_key].slot_id),
                    'slot2': str(slot.slot_id)
                })
            else:
                venue_bookings[venue_key] = slot

            lecturer_key = (slot.lecturer, slot.day, slot.time_slot, slot.week_number)
            if lecturer_key in lecturer_bookings:
                conflicts.append({
                    'type': 'lecturer_conflict',
                    'message': f'Lecturer {slot.lecturer.user.get_full_name()} double booked on {slot.day} {slot.time_slot} week {slot.week_number}',
                    'slot1': str(lecturer_bookings[lecturer_key].slot_id),
                    'slot2': str(slot.slot_id)
                })
            else:
                lecturer_bookings[lecturer_key] = slot

        return conflicts


class ResolveConflictsView(APIView):
    permission_classes = [IsAuthenticated, CanGenerateTimetable]

    def post(self, request):
        timetable_id = request.data.get('timetable_id')
        if not timetable_id:
            return Response({
                'success': False,
                'message': 'Timetable ID is required'
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            timetable = Timetable.objects.get(timetable_id=timetable_id)
            slots = TimetableSlot.objects.filter(timetable=timetable).select_related('unit', 'lecturer', 'venue')

            constraint_solver = ConstraintSolver()

            slots_data = []
            for slot in slots:
                slots_data.append({
                    'slot_id': str(slot.slot_id),
                    'unit_id': str(slot.unit.unit_id),
                    'lecturer_id': str(slot.lecturer.lecturer_id),
                    'venue_id': str(slot.venue.venue_id),
                    'day': slot.day,
                    'time_slot': slot.time_slot,
                    'week_number': slot.week_number,
                    'required_capacity': 30
                })

            constraints_data = self.get_constraints_data(timetable)
            valid_slots, conflicts = constraint_solver.apply_constraints(
                slots_data, constraints_data
            )

            resolved_count = 0
            for conflict in conflicts:
                if conflict.get('resolved'):
                    slot_data = conflict['slot']
                    try:
                        slot = TimetableSlot.objects.get(slot_id=slot_data['slot_id'])
                        if 'venue_id' in slot_data:
                            new_venue = Venue.objects.get(venue_id=slot_data['venue_id'])
                            slot.venue = new_venue
                            slot.save()
                            resolved_count += 1
                    except (TimetableSlot.DoesNotExist, Venue.DoesNotExist):
                        pass

            return Response({
                'success': True,
                'message': f'Resolved {resolved_count} conflicts',
                'resolved': resolved_count,
                'remaining_conflicts': len([c for c in conflicts if not c.get('resolved')])
            })

        except Timetable.DoesNotExist:
            return Response({
                'success': False,
                'message': 'Timetable not found'
            }, status=status.HTTP_404_NOT_FOUND)

    def get_constraints_data(self, timetable):
        unit_ids = TimetableSlot.objects.filter(
            timetable=timetable
        ).values_list('unit_id', flat=True).distinct()
        units = Unit.objects.filter(unit_id__in=unit_ids)
        lecturers = Lecturer.objects.all()
        venues = Venue.objects.filter(
            Q(school=timetable.school) | Q(is_shared=True),
            is_active=True
        )

        return {
            'units': [
                {
                    'unit_id': str(u.unit_id),
                    'expected_students': StudentUnit.objects.filter(unit=u).count()
                }
                for u in units
            ],
            'lecturers': [
                {
                    'lecturer_id': str(l.lecturer_id),
                    'max_weekly_hours': l.max_weekly_hours
                }
                for l in lecturers
            ],
            'venues': [
                {
                    'venue_id': str(v.venue_id),
                    'capacity': v.capacity,
                    'name': v.name
                }
                for v in venues
            ]
        }


# ========== DAY / WEEK / MONTH VIEWS ==========
class TimetableDayView(APIView):
    """Returns slots for a specific day."""
    permission_classes = [IsAuthenticated, CanViewTimetable]

    def get(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            day = request.query_params.get('day')
            if not day:
                return Response({'success': False, 'message': 'Day parameter is required'}, status=status.HTTP_400_BAD_REQUEST)

            slots = TimetableSlot.objects.filter(timetable=timetable, day=day).select_related('unit', 'lecturer', 'venue')
            serializer = TimetableSlotSerializer(slots, many=True)
            return Response({'success': True, 'slots': serializer.data})
        except Timetable.DoesNotExist:
            return Response({'success': False, 'message': 'Timetable not found'}, status=status.HTTP_404_NOT_FOUND)


class TimetableWeekView(APIView):
    """Returns slots for a specific week number."""
    permission_classes = [IsAuthenticated, CanViewTimetable]

    def get(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            week = request.query_params.get('week')
            if not week:
                return Response({'success': False, 'message': 'Week parameter is required'}, status=status.HTTP_400_BAD_REQUEST)

            slots = TimetableSlot.objects.filter(timetable=timetable, week_number=week).select_related('unit', 'lecturer', 'venue')
            serializer = TimetableSlotSerializer(slots, many=True)
            return Response({'success': True, 'slots': serializer.data})
        except Timetable.DoesNotExist:
            return Response({'success': False, 'message': 'Timetable not found'}, status=status.HTTP_404_NOT_FOUND)


class TimetableMonthView(APIView):
    """Returns slots for a specific month (based on week numbers, assuming 4 weeks per month)."""
    permission_classes = [IsAuthenticated, CanViewTimetable]

    def get(self, request, pk):
        try:
            timetable = Timetable.objects.get(timetable_id=pk)
            month = request.query_params.get('month')
            if not month:
                return Response({'success': False, 'message': 'Month parameter is required'}, status=status.HTTP_400_BAD_REQUEST)

            month_week_ranges = {
                1: [1, 2, 3, 4],
                2: [5, 6, 7, 8],
                3: [9, 10, 11, 12],
                4: [13, 14, 15, 16],
            }
            try:
                month_int = int(month)
                weeks = month_week_ranges.get(month_int, [])
            except ValueError:
                return Response({'success': False, 'message': 'Month must be a number'}, status=status.HTTP_400_BAD_REQUEST)

            slots = TimetableSlot.objects.filter(timetable=timetable, week_number__in=weeks).select_related('unit', 'lecturer', 'venue')
            serializer = TimetableSlotSerializer(slots, many=True)
            return Response({'success': True, 'slots': serializer.data})
        except Timetable.DoesNotExist:
            return Response({'success': False, 'message': 'Timetable not found'}, status=status.HTTP_404_NOT_FOUND)