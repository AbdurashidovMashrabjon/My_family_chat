from rest_framework import serializers
from .models import Message, MessageStatus


class MessageStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageStatus
        fields = ['user_id', 'status', 'updated_at']
