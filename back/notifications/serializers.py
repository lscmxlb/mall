from rest_framework import serializers
from .models import SMSLog, EmailLog


class SMSLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = SMSLog
        fields = '__all__'
        read_only_fields = ['status', 'sent_at', 'provider_msg_id', 'error_msg']


class EmailLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailLog
        fields = '__all__'
        read_only_fields = ['status', 'sent_at', 'error_msg']
