import os
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.files.storage import default_storage
from ..models import CustomUser
from ..forms import UserProfileForm
from ..serializers import CustomUserSerializer

class ProfileUpdateView(APIView):
    """
    Update user profile (including profile picture).
    Accepts PUT with multipart/form-data.
    Fields: first_name, last_name, phone_number, profile_picture (file), remove_picture (flag)
    """
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def put(self, request):
        user = request.user
        form = UserProfileForm(request.data, request.FILES, instance=user)

        if not form.is_valid():
            return Response({'detail': 'Invalid data', 'errors': form.errors}, status=400)

        # Handle profile picture removal
        if request.data.get('remove_picture') == 'true' and user.profile_picture:
            # Delete the file from storage
            if user.profile_picture and os.path.isfile(user.profile_picture.path):
                os.remove(user.profile_picture.path)
            user.profile_picture = None

        form.save()
        # Return updated user data
        serializer = CustomUserSerializer(user)
        return Response({'success': True, 'message': 'Profile updated', 'data': serializer.data})