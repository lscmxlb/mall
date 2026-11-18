"""工单序列化（M4-8）。"""
from rest_framework import serializers

from .models import Request, RequestEscalation, RequestType, RequestUpdate


def _user_name(user):
    if user is None:
        return ''
    return user.get_full_name() or user.username


class RequestTypeSerializer(serializers.ModelSerializer):
    open_count = serializers.SerializerMethodField()

    class Meta:
        model = RequestType
        fields = [
            'id', 'code', 'name', 'description', 'response_hours', 'resolve_hours',
            'auto_escalate', 'is_active', 'open_count', 'created_at', 'updated_at',
        ]

    def get_open_count(self, obj):
        return obj.requests.filter(status__in=('new', 'in_progress')).count()


class RequestTypeWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    response_hours = serializers.IntegerField(required=False, min_value=0)
    resolve_hours = serializers.IntegerField(required=False, min_value=1)
    auto_escalate = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)


class RequestUpdateSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = RequestUpdate
        fields = [
            'id', 'body', 'is_internal', 'is_escalation', 'created_by',
            'created_by_name', 'created_at',
        ]

    def get_created_by_name(self, obj):
        return _user_name(obj.created_by)


class RequestEscalationSerializer(serializers.ModelSerializer):
    escalated_to_name = serializers.SerializerMethodField()

    class Meta:
        model = RequestEscalation
        fields = [
            'id', 'level', 'reason', 'escalated_to', 'escalated_to_name', 'created_at',
        ]

    def get_escalated_to_name(self, obj):
        return _user_name(obj.escalated_to)


class RequestListSerializer(serializers.ModelSerializer):
    request_type_name = serializers.CharField(
        source='request_type.name', read_only=True)
    requester_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    priority_display = serializers.CharField(
        source='get_priority_display', read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True)
    source_display = serializers.CharField(
        source='get_source_display', read_only=True)
    overdue_response = serializers.BooleanField(
        source='is_overdue_response', read_only=True)
    overdue_resolve = serializers.BooleanField(
        source='is_overdue_resolve', read_only=True)

    class Meta:
        model = Request
        fields = [
            'id', 'code', 'request_type', 'request_type_name', 'summary', 'priority',
            'priority_display', 'status', 'status_display', 'source', 'source_display',
            'requester',
            'requester_name', 'assigned_to', 'assigned_to_name', 'due_response_at',
            'due_resolve_at', 'first_response_at', 'resolved_at', 'escalation_level',
            'last_escalated_at', 'overdue_response', 'overdue_resolve', 'created_at',
        ]

    def get_requester_name(self, obj):
        return _user_name(obj.requester)

    def get_assigned_to_name(self, obj):
        return _user_name(obj.assigned_to)


class RequestSerializer(RequestListSerializer):
    updates = RequestUpdateSerializer(many=True, read_only=True)
    escalations = RequestEscalationSerializer(many=True, read_only=True)
    aftersale = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta(RequestListSerializer.Meta):
        fields = RequestListSerializer.Meta.fields + [
            'description', 'partner', 'aftersale', 'email_from', 'email_message_id',
            'closed_at', 'updates', 'escalations',
        ]


class RequestWriteSerializer(serializers.Serializer):
    request_type_id = serializers.IntegerField(required=False)
    summary = serializers.CharField(required=False, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=Request.Priority.choices, required=False)
    requester_id = serializers.IntegerField(required=False, allow_null=True)
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    partner_id = serializers.IntegerField(required=False, allow_null=True)


class RequestUpdateWriteSerializer(serializers.Serializer):
    body = serializers.CharField()
    is_internal = serializers.BooleanField(required=False, default=False)


class RequestAssignWriteSerializer(serializers.Serializer):
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)


class RequestEscalateWriteSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)
    escalated_to_id = serializers.IntegerField(required=False, allow_null=True)
    level = serializers.IntegerField(required=False, min_value=1)


class RequestFromEmailSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=200)
    body = serializers.CharField(required=False, allow_blank=True)
    sender = serializers.CharField(required=False, allow_blank=True, max_length=255)
    message_id = serializers.CharField(required=False, allow_blank=True, max_length=255)
    request_type_id = serializers.IntegerField(required=False, allow_null=True)
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    requester_id = serializers.IntegerField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=Request.Priority.choices, required=False)


class RequestFromAftersaleSerializer(serializers.Serializer):
    aftersale_id = serializers.IntegerField()
    request_type_id = serializers.IntegerField(required=False, allow_null=True)


class RequestLinkAftersaleSerializer(serializers.Serializer):
    aftersale_id = serializers.IntegerField()


class RequestToAftersaleSerializer(serializers.Serializer):
    order_id = serializers.IntegerField()
    type = serializers.ChoiceField(
        choices=['only_refund', 'return_refund'], required=False, default='only_refund')
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    reason = serializers.CharField(required=False, allow_blank=True)
