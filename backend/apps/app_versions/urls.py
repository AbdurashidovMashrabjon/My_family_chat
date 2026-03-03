from django.urls import path
from .models import get_latest_version

urlpatterns = [
    path('app/version', get_latest_version),
]
