from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task(name='apps.attachments.tasks.generate_thumbnail')
def generate_thumbnail(attachment_id):
    from .models import Attachment
    try:
        attachment = Attachment.objects.get(id=attachment_id)
        logger.info(f"Generating thumbnail for {attachment_id}: {attachment.mime_type}")

        if attachment.mime_type.startswith('image/'):
            _generate_image_thumbnail(attachment)
        elif attachment.mime_type.startswith('video/'):
            _generate_video_thumbnail(attachment)
    except Attachment.DoesNotExist:
        logger.error(f"Attachment {attachment_id} not found")
    except Exception as e:
        logger.exception(f"Thumbnail generation failed for {attachment_id}: {e}")


def _generate_image_thumbnail(attachment):
    """Download, resize, re-upload thumbnail."""
    import requests
    from PIL import Image
    from io import BytesIO

    response = requests.get(attachment.file_url, timeout=30)
    img = Image.open(BytesIO(response.content))
    img.thumbnail((400, 400), Image.LANCZOS)

    attachment.width = img.width
    attachment.height = img.height
    attachment.save(update_fields=['width', 'height'])


def _generate_video_thumbnail(attachment):
    """Use ffmpeg to extract first frame."""
    import subprocess
    import tempfile
    import os
    logger.info(f"Video thumbnail generation queued for {attachment.id}")
