"""审批策略与审批单序列化器（D19 / P2-4）。"""
from rest_framework import serializers

from .models import ApprovalAssignment, ApprovalLog, ApprovalPolicy, ApprovalRecord
from .services import CONDITION_KEYS


class ApprovalPolicySerializer(serializers.ModelSerializer):
    doc_type_display = serializers.CharField(source='get_doc_type_display', read_only=True)
    flow_name = serializers.CharField(source='flow.name', read_only=True)

    class Meta:
        model = ApprovalPolicy
        fields = [
            'id', 'name', 'doc_type', 'doc_type_display', 'condition',
            'flow', 'flow_name', 'priority', 'is_active',
            'created_at', 'updated_at',
        ]

    def validate_condition(self, value):
        if value in (None, {}):
            return value
        if not isinstance(value, dict):
            raise serializers.ValidationError('condition 必须是 JSON 对象')
        unknown = set(value) - CONDITION_KEYS
        if unknown:
            supported = '、'.join(sorted(CONDITION_KEYS))
            raise serializers.ValidationError(
                f'不支持的条件键：{"、".join(sorted(unknown))}（支持：{supported}）'
            )
        for key, val in value.items():
            if key == 'partner_id':
                if isinstance(val, bool) or not isinstance(val, int):
                    raise serializers.ValidationError('partner_id 必须是整数')
            elif isinstance(val, bool) or not isinstance(val, (int, float)):
                raise serializers.ValidationError(f'{key} 必须是数字')
        return value


class ApprovalLogSerializer(serializers.ModelSerializer):
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    username = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalLog
        fields = ['id', 'action', 'action_display', 'comment', 'username', 'created_at']

    def get_username(self, obj):
        return obj.user.username if obj.user else ''


class ApprovalAssignmentSerializer(serializers.ModelSerializer):
    node_name = serializers.CharField(source='node.name', read_only=True)
    assigned_to_name = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalAssignment
        fields = [
            'id', 'node', 'node_name', 'assigned_to', 'assigned_to_name',
            'status', 'assigned_at', 'completed_at',
        ]

    def get_assigned_to_name(self, obj):
        return obj.assigned_to.username if obj.assigned_to else ''


class ApprovalRecordSerializer(serializers.ModelSerializer):
    flow_name = serializers.CharField(source='flow.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    object_repr = serializers.SerializerMethodField()
    current_node_name = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalRecord
        fields = [
            'id', 'doc_type', 'flow', 'flow_name', 'object_id', 'object_repr',
            'status', 'status_display', 'current_node', 'current_node_name',
            'created_by_name', 'context',
            'created_at', 'updated_at', 'approved_at', 'rejected_at', 'cancelled_at',
        ]

    def get_object_repr(self, obj):
        target = obj.content_object
        return str(target) if target is not None else ''

    def get_current_node_name(self, obj):
        return obj.current_node.name if obj.current_node else ''

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class ApprovalRecordDetailSerializer(ApprovalRecordSerializer):
    logs = ApprovalLogSerializer(many=True, read_only=True)
    assignments = ApprovalAssignmentSerializer(many=True, read_only=True)

    class Meta(ApprovalRecordSerializer.Meta):
        fields = ApprovalRecordSerializer.Meta.fields + ['logs', 'assignments']
