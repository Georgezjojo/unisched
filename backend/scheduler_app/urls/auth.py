# backend/scheduler_app/urls/auth.py
from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from scheduler_app.views.auth_views import (
    login_view,
    register_view,
    change_password_view,
    logout_view,                     # now included
)
# Uncomment when implemented
# from scheduler_app.views.auth_views import verify_email_view, forgot_password_view, reset_password_view

urlpatterns = [
    # JWT Authentication (built-in)
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # Custom authentication (function-based views)
    path('login/', login_view, name='login'),
    path('register/', register_view, name='register'),
    path('change-password/', change_password_view, name='change_password'),
    path('logout/', logout_view, name='logout'),

    # Uncomment and implement these when needed
    # path('verify-email/<str:token>/', verify_email_view, name='verify_email'),
    # path('forgot-password/', forgot_password_view, name='forgot_password'),
    # path('reset-password/<str:token>/', reset_password_view, name='reset_password'),
]