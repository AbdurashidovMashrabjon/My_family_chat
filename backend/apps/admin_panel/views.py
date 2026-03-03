from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from django.db.models import Count
from django.utils import timezone
from datetime import timedelta

from apps.auth_app.models import User, Invite
from apps.auth_app.serializers import UserSerializer
from apps.chats.models import Chat
from apps.app_versions.models import AppVersion


class AdminPagination(PageNumberPagination):
    page_size = 50


@api_view(['GET'])
@permission_classes([IsAdminUser])
def list_users(request):
    search = request.query_params.get('search', '')
    status_filter = request.query_params.get('status', '')

    qs = User.objects.all().order_by('-created_at')
    if search:
        qs = qs.filter(phone__icontains=search) | qs.filter(username__icontains=search)
    if status_filter:
        qs = qs.filter(status=status_filter)

    paginator = AdminPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(UserSerializer(page, many=True).data)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def ban_user(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        user.status = User.Status.BANNED
        user.save()
        return Response({'detail': f'User {user.phone} banned'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def unban_user(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        user.status = User.Status.ACTIVE
        user.save()
        return Response({'detail': f'User {user.phone} unbanned'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def approve_user(request, user_id):
    try:
        user = User.objects.get(id=user_id, status=User.Status.PENDING)
        user.status = User.Status.ACTIVE
        user.save()
        return Response({'detail': f'User {user.phone} approved'})
    except User.DoesNotExist:
        return Response({'error': 'User not found or not pending'}, status=404)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def delete_user(request, user_id):
    try:
        user = User.objects.get(id=user_id)
        user.status = User.Status.DELETED
        user.is_active = False
        user.save()
        return Response({'detail': 'User deleted'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def create_invite(request):
    import secrets
    code = secrets.token_urlsafe(10)
    max_uses = request.data.get('max_uses', 1)
    expires_hours = request.data.get('expires_hours', 48)

    invite = Invite.objects.create(
        code=code,
        created_by=request.user,
        max_uses=max_uses,
        expires_at=timezone.now() + timedelta(hours=expires_hours)
    )
    return Response({'code': invite.code, 'expires_at': invite.expires_at})


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics(request):
    now = timezone.now()
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(days=7)

    from apps.messages.models import Message
    from apps.chats.models import Chat

    data = {
        'total_users': User.objects.filter(status=User.Status.ACTIVE).count(),
        'pending_users': User.objects.filter(status=User.Status.PENDING).count(),
        'banned_users': User.objects.filter(status=User.Status.BANNED).count(),
        'dau': User.objects.filter(last_seen_at__gte=day_ago).count(),
        'wau': User.objects.filter(last_seen_at__gte=week_ago).count(),
        'total_chats': Chat.objects.count(),
        'messages_today': Message.objects.filter(created_at__gte=day_ago).count(),
        'messages_this_week': Message.objects.filter(created_at__gte=week_ago).count(),
    }
    return Response(data)


@api_view(['GET', 'POST'])
@permission_classes([IsAdminUser])
def manage_app_versions(request):
    if request.method == 'GET':
        versions = AppVersion.objects.all()[:20]
        from rest_framework import serializers

        class VersionSerializer(serializers.ModelSerializer):
            class Meta:
                model = AppVersion
                fields = '__all__'

        return Response(VersionSerializer(versions, many=True).data)

    # POST - create new version
    required = ['version_code', 'version_name', 'apk_url', 'sha256', 'changelog']
    for field in required:
        if not request.data.get(field):
            return Response({'error': f'{field} required'}, status=400)

    version = AppVersion.objects.create(
        version_code=request.data['version_code'],
        version_name=request.data['version_name'],
        apk_url=request.data['apk_url'],
        sha256=request.data['sha256'],
        changelog=request.data['changelog'],
        file_size_bytes=request.data.get('file_size_bytes', 0),
        is_latest=request.data.get('is_latest', True),
    )
    return Response({'detail': 'Version created', 'id': str(version.id)}, status=201)
