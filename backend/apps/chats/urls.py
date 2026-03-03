from django.urls import path
from . import views

urlpatterns = [
    path('chats', views.list_chats),
    path('chats/direct', views.create_direct_chat),
    path('chats/group', views.create_group_chat),
    path('chats/<uuid:chat_id>', views.get_chat),
    path('chats/<uuid:chat_id>/members', views.add_member),
    path('chats/<uuid:chat_id>/members/<uuid:user_id>', views.remove_member),
    path('chats/<uuid:chat_id>/mute', views.mute_chat),
]
