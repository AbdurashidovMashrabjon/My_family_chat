from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('django-admin/', admin.site.urls),

    # API v1
    path('api/auth/', include('apps.auth_app.urls')),
    path('api/', include('apps.chats.urls')),
    path('api/', include('apps.messages.urls')),
    path('api/', include('apps.attachments.urls')),
    path('api/', include('apps.app_versions.urls')),
    path('api/admin/', include('apps.admin_panel.urls')),

    # API docs
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
