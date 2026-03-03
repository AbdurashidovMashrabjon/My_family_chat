import boto3
from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Attachment


def get_max_size_bytes(mime_type):
    if mime_type.startswith('image/'):
        return settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    elif mime_type.startswith('video/'):
        return settings.MAX_VIDEO_SIZE_MB * 1024 * 1024
    else:
        return settings.MAX_FILE_SIZE_MB * 1024 * 1024


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def presign_upload(request):
    file_name = request.data.get('file_name')
    mime_type = request.data.get('mime_type')
    size_bytes = request.data.get('size_bytes')
    sha256 = request.data.get('sha256')

    if not all([file_name, mime_type, size_bytes, sha256]):
        return Response({'error': 'file_name, mime_type, size_bytes, sha256 required'}, status=400)

    if mime_type not in settings.ALLOWED_FILE_TYPES:
        return Response({'error': f'File type {mime_type} not allowed'}, status=400)

    max_size = get_max_size_bytes(mime_type)
    if int(size_bytes) > max_size:
        return Response({'error': f'File too large. Max: {max_size // (1024*1024)}MB'}, status=400)

    attachment = Attachment.objects.create(
        uploaded_by=request.user,
        storage_provider='S3' if settings.USE_S3 else 'LOCAL',
        file_url='',  # Will be set after upload
        file_name=file_name,
        mime_type=mime_type,
        size_bytes=size_bytes,
        sha256=sha256,
    )

    if settings.USE_S3:
        s3_client = boto3.client(
            's3',
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            endpoint_url=settings.AWS_S3_ENDPOINT_URL,
            region_name=settings.AWS_S3_REGION_NAME,
        )
        s3_key = f"media/{request.user.id}/{attachment.id}/{file_name}"
        presigned_url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': settings.AWS_STORAGE_BUCKET_NAME,
                'Key': s3_key,
                'ContentType': mime_type,
            },
            ExpiresIn=3600,
        )
        file_url = f"https://{settings.AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com/{s3_key}"
        attachment.file_url = file_url
        attachment.save()

        return Response({
            'upload_url': presigned_url,
            'file_url': file_url,
            'attachment_id': str(attachment.id),
        })
    else:
        # For local dev - return a direct upload endpoint
        return Response({
            'upload_url': f'/api/attachments/{attachment.id}/upload',
            'file_url': f'/media/{attachment.id}/{file_name}',
            'attachment_id': str(attachment.id),
        })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def confirm_upload(request, attachment_id):
    """Called after client uploads to S3, triggers thumbnail generation."""
    try:
        attachment = Attachment.objects.get(id=attachment_id, uploaded_by=request.user)
    except Attachment.DoesNotExist:
        return Response({'error': 'Not found'}, status=404)

    # Trigger thumbnail generation
    from celery import current_app
    if attachment.mime_type.startswith('image/') or attachment.mime_type.startswith('video/'):
        current_app.send_task(
            'apps.attachments.tasks.generate_thumbnail',
            args=[str(attachment.id)]
        )

    return Response({'detail': 'Upload confirmed', 'attachment_id': str(attachment.id)})
