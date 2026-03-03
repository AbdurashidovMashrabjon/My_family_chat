import uuid
from django.db import models
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


class AppVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    platform = models.CharField(max_length=10, default='android')
    version_code = models.IntegerField()
    version_name = models.CharField(max_length=20)
    apk_url = models.URLField(max_length=2000)
    sha256 = models.CharField(max_length=64)
    changelog = models.TextField()
    file_size_bytes = models.BigIntegerField(default=0)
    released_at = models.DateTimeField(auto_now_add=True)
    is_latest = models.BooleanField(default=False)

    class Meta:
        db_table = 'app_versions'
        ordering = ['-version_code']

    def save(self, *args, **kwargs):
        if self.is_latest:
            AppVersion.objects.filter(platform=self.platform).exclude(id=self.id).update(is_latest=False)
        super().save(*args, **kwargs)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_latest_version(request):
    platform = request.query_params.get('platform', 'android')
    try:
        version = AppVersion.objects.get(platform=platform, is_latest=True)
        return Response({
            'latest_version_code': version.version_code,
            'latest_version_name': version.version_name,
            'apk_url': version.apk_url,
            'changelog': version.changelog,
            'sha256': version.sha256,
            'file_size_bytes': version.file_size_bytes,
            'released_at': version.released_at,
        })
    except AppVersion.DoesNotExist:
        return Response({'error': 'No version published'}, status=404)
