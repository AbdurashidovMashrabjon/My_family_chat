import hashlib
import random
import string
import bcrypt
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from django.core.cache import cache

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from .models import User, OTPRequest, Device, Invite
from .serializers import UserSerializer, RegisterSerializer, UpdateProfileSerializer


def generate_otp(length=6):
    return ''.join(random.choices(string.digits, k=length))


def get_rate_limit_key(phone):
    return f"otp_rate:{phone}"


def check_rate_limit(phone):
    key = get_rate_limit_key(phone)
    count = cache.get(key, 0)
    return count < settings.OTP_RATE_LIMIT_PER_HOUR


def increment_rate_limit(phone):
    key = get_rate_limit_key(phone)
    count = cache.get(key, 0)
    cache.set(key, count + 1, timeout=3600)


def send_otp(phone, otp):
    backend = settings.OTP_BACKEND
    if backend == 'twilio':
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=f"FamilyChat verification code: {otp}",
            from_=settings.TWILIO_PHONE_NUMBER,
            to=phone
        )
    elif backend == 'manual':
        # In development: log OTP to console
        import logging
        logging.getLogger(__name__).warning(f"[DEV OTP] Phone: {phone}, OTP: {otp}")
    # Add telegram/email backends as needed


@api_view(['POST'])
@permission_classes([AllowAny])
def request_otp(request):
    phone = request.data.get('phone', '').strip()
    if not phone:
        return Response({'error': 'Phone number required'}, status=400)

    # Rate limit
    if not check_rate_limit(phone):
        return Response({'error': 'Too many OTP requests. Try again later.'}, status=429)

    otp = generate_otp()
    otp_hash = bcrypt.hashpw(otp.encode(), bcrypt.gensalt()).decode()
    expires_at = timezone.now() + timedelta(seconds=settings.OTP_EXPIRY_SECONDS)

    otp_request = OTPRequest.objects.create(
        phone=phone,
        otp_hash=otp_hash,
        expires_at=expires_at,
    )

    try:
        send_otp(phone, otp)
    except Exception as e:
        otp_request.delete()
        return Response({'error': 'Failed to send OTP'}, status=500)

    increment_rate_limit(phone)
    return Response({'request_id': str(otp_request.id)})


@api_view(['POST'])
@permission_classes([AllowAny])
def verify_otp(request):
    request_id = request.data.get('request_id')
    otp = request.data.get('otp', '').strip()

    try:
        otp_request = OTPRequest.objects.get(id=request_id, is_used=False)
    except OTPRequest.DoesNotExist:
        return Response({'error': 'Invalid or expired OTP request'}, status=400)

    if timezone.now() > otp_request.expires_at:
        return Response({'error': 'OTP expired'}, status=400)

    if otp_request.attempts >= settings.OTP_MAX_ATTEMPTS:
        return Response({'error': 'Too many failed attempts'}, status=400)

    if not bcrypt.checkpw(otp.encode(), otp_request.otp_hash.encode()):
        otp_request.attempts += 1
        otp_request.save()
        return Response({'error': 'Invalid OTP'}, status=400)

    otp_request.is_used = True
    otp_request.save()

    user, created = User.objects.get_or_create(
        phone=otp_request.phone,
        defaults={'status': User.Status.PENDING}
    )

    if user.status == User.Status.BANNED:
        return Response({'error': 'Account banned'}, status=403)

    if user.status == User.Status.DELETED:
        return Response({'error': 'Account not found'}, status=404)

    refresh = RefreshToken.for_user(user)
    return Response({
        'access_token': str(refresh.access_token),
        'refresh_token': str(refresh),
        'user': UserSerializer(user).data,
    })


@api_view(['POST'])
@permission_classes([AllowAny])
def refresh_token(request):
    token = request.data.get('refresh_token')
    if not token:
        return Response({'error': 'refresh_token required'}, status=400)
    try:
        refresh = RefreshToken(token)
        return Response({'access_token': str(refresh.access_token)})
    except TokenError:
        return Response({'error': 'Invalid or expired token'}, status=401)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    token = request.data.get('refresh_token')
    if token:
        try:
            RefreshToken(token).blacklist()
        except Exception:
            pass
    return Response({'detail': 'Logged out'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_me(request):
    return Response(UserSerializer(request.user).data)


@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def update_me(request):
    serializer = UpdateProfileSerializer(request.user, data=request.data, partial=True)
    if serializer.is_valid():
        serializer.save()
        return Response(UserSerializer(request.user).data)
    return Response(serializer.errors, status=400)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def register_device(request):
    fcm_token = request.data.get('fcm_token')
    device_name = request.data.get('device_name', '')
    if not fcm_token:
        return Response({'error': 'fcm_token required'}, status=400)

    Device.objects.update_or_create(
        fcm_token=fcm_token,
        defaults={'user': request.user, 'device_name': device_name}
    )
    return Response({'detail': 'Device registered'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def block_user(request, user_id):
    try:
        target = User.objects.get(id=user_id)
        request.user.block_user(target)
        return Response({'detail': 'User blocked'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def unblock_user(request, user_id):
    try:
        target = User.objects.get(id=user_id)
        request.user.unblock_user(target)
        return Response({'detail': 'User unblocked'})
    except User.DoesNotExist:
        return Response({'error': 'User not found'}, status=404)


@api_view(['GET'])
@permission_classes([AllowAny])
def validate_invite(request, code):
    try:
        invite = Invite.objects.get(code=code)
        if not invite.is_valid:
            return Response({'error': 'Invite expired or used'}, status=400)
        return Response({'valid': True, 'code': code})
    except Invite.DoesNotExist:
        return Response({'error': 'Invalid invite code'}, status=404)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def sync_contacts(request):
    phones = request.data.get('phones', [])
    if not isinstance(phones, list):
        return Response({'error': 'phones must be a list'}, status=400)

    matched = User.objects.filter(
        phone__in=phones,
        status=User.Status.ACTIVE
    ).exclude(id=request.user.id)

    return Response({'matched_users': UserSerializer(matched, many=True).data})
