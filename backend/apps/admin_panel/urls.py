from django.urls import path
from . import views

urlpatterns = [
    path('users', views.list_users),
    path('users/<uuid:user_id>/ban', views.ban_user),
    path('users/<uuid:user_id>/unban', views.unban_user),
    path('users/<uuid:user_id>/approve', views.approve_user),
    path('users/<uuid:user_id>/delete', views.delete_user),
    path('invites/create', views.create_invite),
    path('analytics', views.analytics),
    path('app-versions', views.manage_app_versions),
]
