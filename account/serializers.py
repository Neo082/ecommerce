
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Address, User


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = [
            'email',
            'username',
            'phone_number',
            'password',
            'password2',
        ]

    def validate(self, attrs):

        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError(
                'Passwords do not match'
            )

        validate_password(attrs['password'])

        return attrs

    def create(self, validated_data):

        validated_data.pop('password2')

        password = validated_data.pop('password')

        user = User(**validated_data)

        user.set_password(password)

        user.save()

        return user


class ProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'username',
            'phone_number',
        ]


class ProfileUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            'username',
            'phone_number',
        ]


class ChangePasswordSerializer(serializers.Serializer):

    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    new_password2 = serializers.CharField(write_only=True)

    def validate(self, attrs):

        user = self.context['request'].user

        if not user.check_password(attrs['old_password']):
            raise serializers.ValidationError(
                {
                    'old_password': 'Wrong password'
                }
            )

        if attrs['new_password'] != attrs['new_password2']:
            raise serializers.ValidationError(
                {
                    'new_password': 'Passwords do not match'
                }
            )

        if attrs['old_password'] == attrs['new_password']:
            raise serializers.ValidationError(
                {
                    'new_password':
                    'New password must be different from old password'
                }
            )

        validate_password(
            attrs['new_password'],
            user=user,
        )

        return attrs

    def save(self):

        user = self.context['request'].user

        user.set_password(
            self.validated_data['new_password']
        )

        user.save()

        return user


class LogoutSerializer(serializers.Serializer):

    refresh = serializers.CharField()

    def validate(self, attrs):

        self.token = attrs['refresh']

        return attrs

    def save(self):

        try:
            RefreshToken(self.token).blacklist()

        except Exception:
            raise serializers.ValidationError(
                'Invalid token'
            )


class AddressSerializer(serializers.ModelSerializer):

    class Meta:
        model = Address
        fields = [
            'id',
            'title',
            'recipient_name',
            'phone_number',
            'province',
            'city',
            'postal_code',
            'address',
            'is_default',
            'created_at',
            'updated_at',
        ]

        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
        ]