from rest_framework import serializers
from .models import AppTabbar, AppHomeNav, AppCenterNav


class AppTabbarSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppTabbar
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class AppHomeNavSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppHomeNav
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']


class AppCenterNavSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppCenterNav
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
