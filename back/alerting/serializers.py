"""告警序列化（M4-13）。"""
from rest_framework import serializers

from .models import Alert, AlertRecipient, AlertRule


def _user_name(user):
    if user is None:
        return ''
    return user.get_full_name() or user.username


class RecipientSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    channel_display = serializers.CharField(source='get_channel_display', read_only=True)

    class Meta:
        model = AlertRecipient
        fields = [
            'id', 'rule', 'user', 'user_name', 'channel', 'channel_display',
            'target', 'created_at',
        ]

    def get_user_name(self, obj):
        return _user_name(obj.user)


class AlertRuleSerializer(serializers.ModelSerializer):
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    recipients = RecipientSerializer(many=True, read_only=True)
    open_count = serializers.SerializerMethodField()

    class Meta:
        model = AlertRule
        fields = [
            'id', 'code', 'name', 'description', 'sql_text', 'severity',
            'severity_display', 'message_template', 'dedup_minutes', 'is_active',
            'last_run_at', 'last_count', 'open_count', 'recipients', 'created_at',
        ]

    def get_open_count(self, obj):
        return obj.alerts.filter(status=Alert.Status.OPEN).count()


class AlertRuleWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    sql_text = serializers.CharField(required=False)
    severity = serializers.ChoiceField(choices=AlertRule.Severity.choices, required=False)
    message_template = serializers.CharField(
        required=False, allow_blank=True, max_length=300)
    dedup_minutes = serializers.IntegerField(required=False, min_value=0)
    is_active = serializers.BooleanField(required=False)


class AlertSerializer(serializers.ModelSerializer):
    rule_code = serializers.CharField(source='rule.code', read_only=True)
    rule_name = serializers.CharField(source='rule.name', read_only=True)
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    acknowledged_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Alert
        fields = [
            'id', 'rule', 'rule_code', 'rule_name', 'severity', 'severity_display',
            'message', 'payload', 'status', 'status_display', 'occurrence_count',
            'triggered_at', 'acknowledged_by', 'acknowledged_by_name',
            'acknowledged_at', 'closed_at',
        ]

    def get_acknowledged_by_name(self, obj):
        return _user_name(obj.acknowledged_by)


class RecipientWriteSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(required=False, allow_null=True)
    channel = serializers.ChoiceField(
        choices=AlertRecipient.Channel.choices, required=False)
    target = serializers.CharField(required=False, allow_blank=True, max_length=200)
