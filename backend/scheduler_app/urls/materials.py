from django.urls import path
from scheduler_app.views import materials

urlpatterns = [
    path('', materials.materials_list, name='materials-list'),
]