"""
URL configuration for timetable project.
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import TemplateView
from django.contrib.auth import views as auth_views
from rest_framework import permissions
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

# Import contact view
from scheduler_app.views.help_views import ContactAPIView

schema_view = get_schema_view(
    openapi.Info(
        title="University Timetable API",
        default_version='v1',
        description="API for AI-powered timetable scheduling system",
        terms_of_service="https://www.embu.ac.ke/terms/",
        contact=openapi.Contact(email="timetable@embu.ac.ke"),
        license=openapi.License(name="MIT License"),
    ),
    public=True,
    permission_classes=(permissions.AllowAny,),
)

urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # API Documentation
    path('api/docs/', schema_view.with_ui('swagger', cache_timeout=0), name='schema-swagger-ui'),
    path('api/redoc/', schema_view.with_ui('redoc', cache_timeout=0), name='schema-redoc'),

    # Core API endpoints
    path('api/auth/', include('scheduler_app.urls.auth')),
    path('api/users/', include('scheduler_app.urls.users')),
    path('api/timetables/', include('scheduler_app.urls.timetables')),
    path('api/notifications/', include('scheduler_app.urls.notifications')),
    path('api/schools/', include('scheduler_app.urls.schools')),
    path('api/venues/', include('scheduler_app.urls.venues')),
    path('api/reports/', include('scheduler_app.urls.reports')),
    path('api/contact/', ContactAPIView.as_view(), name='contact_api'),

    # All other API endpoints (dashboard, lecturer, hod, dean, student, etc.)
    path('api/', include('scheduler_app.urls')),

    # Frontend URLs
    path('', include('scheduler_app.urls.frontend')),

    # Static pages
    path('help/', TemplateView.as_view(template_name='help.html'), name='help'),
    path('privacy/', TemplateView.as_view(template_name='privacy.html'), name='privacy'),
    path('terms/', TemplateView.as_view(template_name='terms.html'), name='terms'),
    path('contact/', TemplateView.as_view(template_name='contact.html'), name='contact'),

    # Password reset
    path('password-reset/',
         auth_views.PasswordResetView.as_view(
             template_name='registration/password_reset_form.html',
             email_template_name='registration/password_reset_email.html',
             subject_template_name='registration/password_reset_subject.txt'
         ),
         name='password_reset'),
    path('password-reset/done/',
         auth_views.PasswordResetDoneView.as_view(
             template_name='registration/password_reset_done.html'
         ),
         name='password_reset_done'),
    path('password-reset/<uidb64>/<token>/',
         auth_views.PasswordResetConfirmView.as_view(
             template_name='registration/password_reset_confirm.html'
         ),
         name='password_reset_confirm'),
    path('password-reset/complete/',
         auth_views.PasswordResetCompleteView.as_view(
             template_name='registration/password_reset_complete.html'
         ),
         name='password_reset_complete'),
]

# Serve static and media files in development
if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)