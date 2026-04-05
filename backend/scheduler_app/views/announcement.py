from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from datetime import datetime

class AnnouncementListCreateView(APIView):
    """
    List all announcements or create a new one.
    Currently returns mock data for GET; POST is a placeholder.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Return a list of announcements.
        Mock data – replace with real model later.
        """
        data = [
            {
                'title': 'Department Meeting',
                'content': 'All lecturers are requested to attend a department meeting on Friday at 2 PM in Room 101.',
                'created_at': '2026-03-05T09:00:00',
                'type': 'Meeting',
                'important': False
            },
            {
                'title': 'Holiday Notice',
                'content': 'Campus will be closed on Monday, 15th March for public holiday.',
                'created_at': '2026-03-10T10:30:00',
                'type': 'Holiday',
                'important': False
            },
            {
                'title': 'New Timetable Published',
                'content': 'The final exam timetable has been published. Check your email for details.',
                'created_at': '2026-03-08T14:15:00',
                'type': 'Exam',
                'important': True
            }
        ]
        response = Response(data)
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def post(self, request):
        """
        Create a new announcement.
        Not yet implemented – placeholder for future.
        """
        return Response(
            {'detail': 'Announcement creation not implemented yet.'},
            status=status.HTTP_501_NOT_IMPLEMENTED
        )