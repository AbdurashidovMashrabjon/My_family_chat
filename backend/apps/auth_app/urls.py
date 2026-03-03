from django.urls import path
from . import views

urlpatterns = [
    path('auth/request-otp', views.request_otp),
    path('auth/verify-otp', views.verify_otp),
    path('auth/refresh', views.refresh_token),
    path('auth/logout', views.logout),
    path('me', views.get_me),
    path('me/update', views.update_me),
    path('me/device', views.register_device),
    path('contacts/sync', views.sync_contacts),
    path('users/<uuid:user_id>/block', views.block_user),
    path('users/<uuid:user_id>/unblock', views.unblock_user),
    path('invites/<str:code>', views.validate_invite),
]
