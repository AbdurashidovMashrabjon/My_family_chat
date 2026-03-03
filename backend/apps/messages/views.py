from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import serializers
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .models import Message, MessageStatus
from apps.chats.models import ChatMember
from apps.auth_app.serializers import PublicUserSerializer


class AttachmentSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    file_url = serializers.URLField()
    file_name = serializers.CharField()
    mime_type = serializers.CharField()
    size_bytes = serializers.IntegerField()
    width = serializers.IntegerField(allow_null=True)
    height = serializers.IntegerField(allow_null=True)
    duration_sec = serializers.FloatField(allow_null=True)


class MessageSerializer(serializers.ModelSerializer):
    sender = PublicUserSerializer()
    attachment = AttachmentSerializer(allow_null=True)

    class Meta:
        model = Message
        fields = ['id', 'chat_id', 'sender', 'type', 'text', 'attachment',
                  'reply_to_id', 'created_at', 'edited_at', 'deleted_at']


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_messages(request, chat_id):
    get_object_or_404(ChatMember, chat_id=chat_id, user=request.user)

    before = request.query_params.get('before')
    limit = min(int(request.query_params.get('limit', 50)), 100)

    qs = Message.objects.filter(
        chat_id=chat_id,
        deleted_at__isnull=True
    ).select_related('sender', 'attachment').order_by('-created_at')

    if before:
        qs = qs.filter(created_at__lt=before)

    messages = list(qs[:limit])
    messages.reverse()

    return Response(MessageSerializer(messages, many=True).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_message(request, chat_id):
    membership = get_object_or_404(ChatMember, chat_id=chat_id, user=request.user)

    msg_type = request.data.get('type', 'TEXT')
    text = request.data.get('text', '')
    attachment_id = request.data.get('attachment_id')

    if msg_type == 'TEXT' and not text:
        return Response({'error': 'text required for TEXT messages'}, status=400)
    if msg_type != 'TEXT' and not attachment_id:
        return Response({'error': 'attachment_id required for media messages'}, status=400)

    msg = Message.objects.create(
        chat_id=chat_id,
        sender=request.user,
        type=msg_type,
        text=text,
        attachment_id=attachment_id,
    )

    # Async push notification
    from celery import current_app
    current_app.send_task('apps.notifications.tasks.send_push_notifications', args=[str(msg.id)])

    return Response(MessageSerializer(msg).data, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def mark_read(request, message_id):
    msg = get_object_or_404(Message, id=message_id)
    # Verify membership
    get_object_or_404(ChatMember, chat_id=msg.chat_id, user=request.user)

    MessageStatus.objects.update_or_create(
        message=msg, user=request.user,
        defaults={'status': MessageStatus.Status.READ}
    )
    return Response({'detail': 'Marked as read'})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_message(request, message_id):
    msg = get_object_or_404(Message, id=message_id, sender=request.user)
    msg.deleted_at = timezone.now()
    msg.save()
    return Response({'detail': 'Message deleted'})
