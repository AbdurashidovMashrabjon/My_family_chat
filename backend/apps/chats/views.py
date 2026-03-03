from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db.models import Q

from .models import Chat, ChatMember
from .serializers import ChatSerializer, ChatDetailSerializer
from apps.auth_app.models import User


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_chats(request):
    chat_ids = ChatMember.objects.filter(user=request.user).values_list('chat_id', flat=True)
    chats = Chat.objects.filter(id__in=chat_ids).prefetch_related('members__user')
    return Response(ChatSerializer(chats, many=True, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_direct_chat(request):
    target_id = request.data.get('user_id')
    if not target_id:
        return Response({'error': 'user_id required'}, status=400)

    target = get_object_or_404(User, id=target_id, status=User.Status.ACTIVE)

    # Check if direct chat already exists
    existing = Chat.objects.filter(
        type=Chat.Type.DIRECT,
        members__user=request.user
    ).filter(members__user=target).first()

    if existing:
        return Response(ChatSerializer(existing, context={'request': request}).data)

    chat = Chat.objects.create(type=Chat.Type.DIRECT, created_by=request.user)
    ChatMember.objects.create(chat=chat, user=request.user, role=ChatMember.Role.OWNER)
    ChatMember.objects.create(chat=chat, user=target, role=ChatMember.Role.MEMBER)

    return Response(ChatSerializer(chat, context={'request': request}).data, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_group_chat(request):
    title = request.data.get('title', '').strip()
    member_ids = request.data.get('member_ids', [])

    if not title:
        return Response({'error': 'title required'}, status=400)

    chat = Chat.objects.create(type=Chat.Type.GROUP, title=title, created_by=request.user)
    ChatMember.objects.create(chat=chat, user=request.user, role=ChatMember.Role.OWNER)

    for uid in member_ids:
        try:
            u = User.objects.get(id=uid, status=User.Status.ACTIVE)
            if u != request.user:
                ChatMember.objects.get_or_create(
                    chat=chat, user=u,
                    defaults={'role': ChatMember.Role.MEMBER}
                )
        except User.DoesNotExist:
            pass

    return Response(ChatSerializer(chat, context={'request': request}).data, status=201)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_chat(request, chat_id):
    membership = get_object_or_404(ChatMember, chat_id=chat_id, user=request.user)
    return Response(ChatDetailSerializer(membership.chat, context={'request': request}).data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_member(request, chat_id):
    membership = get_object_or_404(ChatMember, chat_id=chat_id, user=request.user)
    if membership.role not in [ChatMember.Role.OWNER, ChatMember.Role.ADMIN]:
        return Response({'error': 'Not authorized'}, status=403)

    user_id = request.data.get('user_id')
    user = get_object_or_404(User, id=user_id, status=User.Status.ACTIVE)
    ChatMember.objects.get_or_create(chat_id=chat_id, user=user, defaults={'role': ChatMember.Role.MEMBER})
    return Response({'detail': 'Member added'})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_member(request, chat_id, user_id):
    membership = get_object_or_404(ChatMember, chat_id=chat_id, user=request.user)
    # Owner/admin can remove, or user can leave themselves
    if str(request.user.id) != str(user_id) and membership.role not in [ChatMember.Role.OWNER, ChatMember.Role.ADMIN]:
        return Response({'error': 'Not authorized'}, status=403)

    ChatMember.objects.filter(chat_id=chat_id, user_id=user_id).delete()
    return Response({'detail': 'Member removed'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def mute_chat(request, chat_id):
    from django.utils import timezone
    from datetime import timedelta
    membership = get_object_or_404(ChatMember, chat_id=chat_id, user=request.user)
    hours = request.data.get('hours', 8)
    membership.muted_until = timezone.now() + timedelta(hours=hours)
    membership.save()
    return Response({'detail': f'Chat muted for {hours} hours'})
