from rest_framework import serializers
from .models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'phone', 'username', 'first_name', 'last_name',
                  'avatar_url', 'bio', 'status', 'show_last_seen',
                  'created_at', 'last_seen_at']
        read_only_fields = ['id', 'phone', 'status', 'created_at', 'last_seen_at']


class PublicUserSerializer(serializers.ModelSerializer):
    last_seen_at = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'avatar_url', 'last_seen_at']

    def get_last_seen_at(self, obj):
        if obj.show_last_seen:
            return obj.last_seen_at
        return None


class UpdateProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'bio', 'show_last_seen']


class RegisterSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=20)
    invite_code = serializers.CharField(required=False)
