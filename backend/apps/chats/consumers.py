import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.utils import timezone

logger = logging.getLogger(__name__)


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope.get('user')
        if not self.user or not self.user.is_authenticated:
            await self.close(code=4001)
            return

        self.user_group = f"user_{self.user.id}"
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        await self.accept()
        await self.update_presence(True)

        # Join all user's chat groups
        chat_ids = await self.get_user_chat_ids()
        for chat_id in chat_ids:
            await self.channel_layer.group_add(f"chat_{chat_id}", self.channel_name)

        logger.info(f"WS connected: {self.user}")

    async def disconnect(self, close_code):
        if hasattr(self, 'user') and self.user.is_authenticated:
            await self.update_presence(False)
            await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            event_type = data.get('type')

            handlers = {
                'message.send': self.handle_message_send,
                'message.read': self.handle_message_read,
                'typing.start': self.handle_typing,
                'typing.stop': self.handle_typing,
                'presence.ping': self.handle_presence_ping,
            }

            handler = handlers.get(event_type)
            if handler:
                await handler(data)
            else:
                await self.send_error('unknown_event', f"Unknown event: {event_type}")
        except json.JSONDecodeError:
            await self.send_error('invalid_json', 'Invalid JSON')
        except Exception as e:
            logger.exception(f"WS error for {self.user}: {e}")
            await self.send_error('server_error', 'Internal error')

    async def handle_message_send(self, data):
        from apps.messages.models import Message
        from apps.messages.serializers import MessageSerializer
        from apps.notifications.tasks import send_push_notifications

        chat_id = data.get('chat_id')
        client_msg_id = data.get('client_msg_id')
        msg_type = data.get('type', 'TEXT')
        text = data.get('text', '')
        attachment_id = data.get('attachment_id')

        if not chat_id:
            await self.send_error('missing_field', 'chat_id required')
            return

        # Verify user is member of chat
        is_member = await self.check_membership(chat_id)
        if not is_member:
            await self.send_error('forbidden', 'Not a member of this chat')
            return

        # Save message
        message = await self.save_message(chat_id, msg_type, text, attachment_id)

        # Ack to sender
        await self.send(json.dumps({
            'type': 'message.ack',
            'client_msg_id': client_msg_id,
            'server_message_id': str(message.id),
            'created_at': message.created_at.isoformat(),
        }))

        # Broadcast to chat group
        msg_data = await self.serialize_message(message)
        await self.channel_layer.group_send(
            f"chat_{chat_id}",
            {'type': 'chat.message', 'message': msg_data, 'sender_channel': self.channel_name}
        )

        # Push notifications (async task)
        from celery import current_app
        current_app.send_task(
            'apps.notifications.tasks.send_push_notifications',
            args=[str(message.id)]
        )

    async def handle_message_read(self, data):
        chat_id = data.get('chat_id')
        message_id = data.get('message_id')
        if not all([chat_id, message_id]):
            return

        await self.mark_message_read(message_id)

        # Notify chat members of read status
        await self.channel_layer.group_send(
            f"chat_{chat_id}",
            {
                'type': 'message.status.update',
                'message_id': message_id,
                'user_id': str(self.user.id),
                'status': 'READ',
            }
        )

    async def handle_typing(self, data):
        chat_id = data.get('chat_id')
        event_type = data.get('type')
        if not chat_id:
            return

        await self.channel_layer.group_send(
            f"chat_{chat_id}",
            {
                'type': 'typing.indicator',
                'chat_id': chat_id,
                'user_id': str(self.user.id),
                'state': 'typing' if event_type == 'typing.start' else 'stopped',
                'sender_channel': self.channel_name,
            }
        )

    async def handle_presence_ping(self, data):
        await self.update_presence(True)
        await self.send(json.dumps({'type': 'presence.pong'}))

    # Channel layer event handlers
    async def chat_message(self, event):
        if event.get('sender_channel') != self.channel_name:
            await self.send(json.dumps({
                'type': 'message.new',
                'message': event['message'],
            }))

    async def message_status_update(self, event):
        await self.send(json.dumps({
            'type': 'message.status',
            'message_id': event['message_id'],
            'user_id': event['user_id'],
            'status': event['status'],
        }))

    async def typing_indicator(self, event):
        if event.get('sender_channel') != self.channel_name:
            await self.send(json.dumps({
                'type': 'typing',
                'chat_id': event['chat_id'],
                'user_id': event['user_id'],
                'state': event['state'],
            }))

    async def presence_update(self, event):
        await self.send(json.dumps({
            'type': 'presence',
            'user_id': event['user_id'],
            'online': event['online'],
        }))

    async def send_error(self, code, message):
        await self.send(json.dumps({'type': 'error', 'code': code, 'message': message}))

    @database_sync_to_async
    def get_user_chat_ids(self):
        from apps.chats.models import ChatMember
        return list(ChatMember.objects.filter(user=self.user).values_list('chat_id', flat=True))

    @database_sync_to_async
    def check_membership(self, chat_id):
        from apps.chats.models import ChatMember
        return ChatMember.objects.filter(chat_id=chat_id, user=self.user).exists()

    @database_sync_to_async
    def save_message(self, chat_id, msg_type, text, attachment_id):
        from apps.messages.models import Message
        return Message.objects.create(
            chat_id=chat_id,
            sender=self.user,
            type=msg_type,
            text=text,
            attachment_id=attachment_id,
        )

    @database_sync_to_async
    def serialize_message(self, message):
        from apps.messages.serializers import MessageSerializer
        return MessageSerializer(message).data

    @database_sync_to_async
    def mark_message_read(self, message_id):
        from apps.messages.models import MessageStatus
        MessageStatus.objects.update_or_create(
            message_id=message_id,
            user=self.user,
            defaults={'status': 'READ'}
        )

    @database_sync_to_async
    def update_presence(self, online):
        from django.conf import settings
        self.user.last_seen_at = timezone.now()
        self.user.save(update_fields=['last_seen_at'])
