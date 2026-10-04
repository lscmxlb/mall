from rest_framework import serializers
from .models import Store


class StoreSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Store
        fields = '__all__'
