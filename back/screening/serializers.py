from rest_framework import serializers
from .models import ScreeningPrice


class ScreeningPriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScreeningPrice
        fields = '__all__'
        read_only_fields = ['created_at']
