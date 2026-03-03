from celery import shared_task
import logging

logger = logging.getLogger(__name__)


@shared_task(name='apps.notifications.tasks.send_push_notifications')
def send_push_notifications(message_id):
    from apps.messages.models import Message
    from apps.auth_app.models import Device
    from apps.chats.models import ChatMember
    from django.conf import settings
    from django.utils import timezone

    try:
        message = Message.objects.select_related('sender', 'chat').get(id=message_id)
        sender = message.sender

        # Get all chat members except sender
        members = ChatMember.objects.filter(
            chat=message.chat
        ).exclude(user=sender).select_related('user')

        for membership in members:
            # Check muted
            if membership.muted_until and membership.muted_until > timezone.now():
                continue

            user = membership.user
            if user.status != 'ACTIVE':
                continue

            # Get devices
            devices = Device.objects.filter(user=user)
            tokens = [d.fcm_token for d in devices if d.fcm_token]

            if not tokens:
                continue

            _send_fcm(tokens, message, sender, settings)

    except Message.DoesNotExist:
        logger.error(f"Message {message_id} not found for push notification")
    except Exception as e:
        logger.exception(f"Push notification error for message {message_id}: {e}")


def _send_fcm(tokens, message, sender, settings):
    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        if not firebase_admin._apps:
            cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_JSON)
            firebase_admin.initialize_app(cred)

        sender_name = sender.get_full_name() if sender else "Someone"
        body = message.text[:100] if message.text else f"Sent a {message.type.lower()}"

        for token in tokens:
            try:
                msg = messaging.Message(
                    notification=messaging.Notification(
                        title=sender_name,
                        body=body,
                    ),
                    data={
                        'chat_id': str(message.chat_id),
                        'message_id': str(message.id),
                        'type': message.type,
                    },
                    android=messaging.AndroidConfig(
                        priority='high',
                        notification=messaging.AndroidNotification(
                            channel_id='messages',
                            priority='high',
                        )
                    ),
                    token=token,
                )
                messaging.send(msg)
            except Exception as e:
                logger.warning(f"FCM send failed for token {token[:20]}...: {e}")

    except ImportError:
        logger.warning("firebase-admin not installed, skipping push notifications")
    except Exception as e:
        logger.exception(f"FCM initialization error: {e}")
