from rest_framework import serializers
from .models import DiyPage


class DiyPageSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    page_type_display = serializers.CharField(source='get_page_type_display', read_only=True)

    class Meta:
        model = DiyPage
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
