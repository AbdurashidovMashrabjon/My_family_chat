from rest_framework import serializers
from .models import Chat, ChatMember
from apps.auth_app.serializers import PublicUserSerializer


class ChatMemberSerializer(serializers.ModelSerializer):
    user = PublicUserSerializer()

    class Meta:
        model = ChatMember
        fields = ['id', 'user', 'role', 'joined_at', 'muted_until']


class ChatSerializer(serializers.ModelSerializer):
    members_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Chat
        fields = ['id', 'type', 'title', 'photo_url', 'created_at', 'members_count', 'last_message']

    def get_members_count(self, obj):
        return obj.members.count()

    def get_last_message(self, obj):
        from apps.messages.models import Message
        from apps.messages.serializers import MessageSerializer
        msg = Message.objects.filter(chat=obj, deleted_at__isnull=True).order_by('-created_at').first()
        if msg:
            return MessageSerializer(msg).data
        return None


class ChatDetailSerializer(ChatSerializer):
    members = ChatMemberSerializer(many=True)

    class Meta(ChatSerializer.Meta):
        fields = ChatSerializer.Meta.fields + ['members']
