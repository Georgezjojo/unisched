"""
Legacy authentication views – redirects to the current implementations.
This file is kept for backward compatibility.
"""

from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework import status
from rest_framework.response import Response

# Import the new function‑based views
from .auth_views import login_view, register_view, logout_view, change_password_view

class LoginView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        return login_view(request._request)

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        return logout_view(request._request)

class RegisterView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        return register_view(request._request)

class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request):
        return change_password_view(request._request)

# The following views were not migrated to the new system.
# They are kept as placeholders returning a "not implemented" message.

class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    def get(self, request, token):
        return Response({
            'success': False,
            'message': 'Email verification not available in this version'
        }, status=status.HTTP_501_NOT_IMPLEMENTED)

class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    def post(self, request):
        return Response({
            'success': False,
            'message': 'Password reset via API not available. Use the Django password reset forms.'
        }, status=status.HTTP_501_NOT_IMPLEMENTED)

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    def post(self, request, token):
        return Response({
            'success': False,
            'message': 'Password reset via API not available. Use the Django password reset forms.'
        }, status=status.HTTP_501_NOT_IMPLEMENTED)