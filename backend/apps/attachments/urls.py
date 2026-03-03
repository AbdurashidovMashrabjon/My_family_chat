from django.urls import path
from . import views

urlpatterns = [
    path('attachments/presign', views.presign_upload),
    path('attachments/<uuid:attachment_id>/confirm', views.confirm_upload),
]
