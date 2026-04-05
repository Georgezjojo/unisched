"""
Legacy API views – redirects to the current implementations.
This file is kept for backward compatibility.
"""

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenVerifyView as SimpleJWTTokenVerifyView

# Import the actual views
from .auth_views import login_view, register_view, profile_view, update_profile_view
from .notifications import UnreadCountView

# Re‑export SimpleJWT's TokenVerifyView
TokenVerifyView = SimpleJWTTokenVerifyView

# Wrapper classes to maintain the old API interface
class LoginAPIView(APIView):
    """Wrapper for the function‑based login_view."""
    def post(self, request):
        return login_view(request)   # Pass DRF request directly

class RegisterAPIView(APIView):
    """Wrapper for the function‑based register_view."""
    def post(self, request):
        return register_view(request)

class UserProfileView(APIView):
    """Wrapper for the profile and update views."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return profile_view(request)

    def patch(self, request):
        return update_profile_view(request)

class NotificationUnreadCountView(APIView):
    """Wrapper for the UnreadCountView."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return UnreadCountView().get(request)