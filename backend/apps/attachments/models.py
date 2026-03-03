import uuid
import hashlib
from django.db import models
from django.conf import settings


class Attachment(models.Model):
    class Provider(models.TextChoices):
        S3 = 'S3', 'S3'
        LOCAL = 'LOCAL', 'Local'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, related_name='attachments'
    )
    storage_provider = models.CharField(max_length=10, choices=Provider.choices, default=Provider.S3)
    file_url = models.URLField(max_length=2000)
    file_name = models.CharField(max_length=500)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.BigIntegerField()
    width = models.IntegerField(null=True, blank=True)
    height = models.IntegerField(null=True, blank=True)
    duration_sec = models.FloatField(null=True, blank=True)
    sha256 = models.CharField(max_length=64)
    thumbnail_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'attachments'
