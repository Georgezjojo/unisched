from django.urls import path
from scheduler_app.views.help_views import ContactAPIView

urlpatterns = [
    path('', ContactAPIView.as_view(), name='contact_api'),
]