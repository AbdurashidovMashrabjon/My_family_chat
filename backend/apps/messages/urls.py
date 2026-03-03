from django.urls import path
from . import views

urlpatterns = [
    path('chats/<uuid:chat_id>/messages', views.list_messages),
    path('chats/<uuid:chat_id>/messages/send', views.send_message),
    path('messages/<uuid:message_id>/read', views.mark_read),
    path('messages/<uuid:message_id>', views.delete_message),
]
