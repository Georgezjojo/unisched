from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from ..models import NotificationPreference
from ..serializers import NotificationPreferenceSerializer

class NotificationPreferenceView(APIView):
    """
    Get or update the current user's notification preferences.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pref, _ = NotificationPreference.objects.get_or_create(user=request.user)
        serializer = NotificationPreferenceSerializer(pref)
        response = Response(serializer.data)
        # Allow browser to cache this response for 60 seconds
        response['Cache-Control'] = 'private, max-age=60'
        return response

    def put(self, request):
        pref, _ = NotificationPreference.objects.get_or_create(user=request.user)
        serializer = NotificationPreferenceSerializer(pref, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)