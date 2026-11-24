"""审批策略与审批单序列化器（D19 / P2-4、P2-5）。

flows/ 系列为 P2-5 管理端配置面：审批流（含节点整体替换）由
`workflow:policy:*` 权限键保护（审批策略配置单元的一部分）。
"""
from django.contrib.auth import get_user_model
from rest_framework import serializers

from roles.models import Role

from .models import (
    ApprovalAssignment,
    ApprovalFlow,
    ApprovalLog,
    ApprovalNode,
    ApprovalNodeState,
    ApprovalPolicy,
    ApprovalRecord,
    ApprovalVote,
    WecomApprovalSetting,
    WecomApprovalSync,
)
from .services import CONDITION_KEYS


def validate_condition_dict(value):
    """条件 JSON 白名单校验（策略命中条件与条件节点共用）。"""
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
        if key in ('partner_id', 'sku_id'):
            if isinstance(val, bool) or not isinstance(val, int):
                raise serializers.ValidationError(f'{key} 必须是整数')
        elif isinstance(val, bool) or not isinstance(val, (int, float)):
            raise serializers.ValidationError(f'{key} 必须是数字')
    return value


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
        return validate_condition_dict(value)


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


class ApprovalNodeStateSerializer(serializers.ModelSerializer):
    node_name = serializers.CharField(source='node.name', read_only=True)
    node_order = serializers.IntegerField(source='node.order', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ApprovalNodeState
        fields = [
            'id', 'node', 'node_name', 'node_order', 'status', 'status_display',
            'started_at', 'completed_at',
        ]


class ApprovalVoteSerializer(serializers.ModelSerializer):
    node_name = serializers.CharField(source='node.name', read_only=True)
    username = serializers.SerializerMethodField()
    decision_display = serializers.CharField(source='get_decision_display', read_only=True)

    class Meta:
        model = ApprovalVote
        fields = [
            'id', 'node', 'node_name', 'user', 'username', 'decision',
            'decision_display', 'comment', 'created_at',
        ]

    def get_username(self, obj):
        return obj.user.username if obj.user else ''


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
    node_states = ApprovalNodeStateSerializer(many=True, read_only=True)
    votes = ApprovalVoteSerializer(many=True, read_only=True)
    # 退回/转办的目标节点选择：随详情下发流程节点，避免前端二次请求
    flow_nodes = serializers.SerializerMethodField()

    class Meta(ApprovalRecordSerializer.Meta):
        fields = ApprovalRecordSerializer.Meta.fields + [
            'logs', 'assignments', 'node_states', 'votes', 'flow_nodes',
        ]

    def get_flow_nodes(self, obj):
        return FlowNodeSerializer(obj.flow.nodes.all(), many=True).data


class FlowNodeSerializer(serializers.ModelSerializer):
    node_type_display = serializers.CharField(source='get_node_type_display', read_only=True)
    user_name = serializers.SerializerMethodField()
    role_name = serializers.SerializerMethodField()

    class Meta:
        model = ApprovalNode
        fields = [
            'id', 'name', 'order', 'node_type', 'node_type_display',
            'user_id', 'user_name', 'role_id', 'role_name',
            'condition_rules', 'timeout_days', 'comments_required',
            'approval_mode', 'approval_ratio', 'remind_days',
        ]

    def get_user_name(self, obj):
        if not obj.user_id:
            return ''
        user = get_user_model().objects.filter(pk=obj.user_id).first()
        return user.get_username() if user else ''

    def get_role_name(self, obj):
        if not obj.role_id:
            return ''
        role = Role.objects.filter(pk=obj.role_id).first()
        return role.name if role else ''


class FlowSerializer(serializers.ModelSerializer):
    node_count = serializers.SerializerMethodField()
    nodes = FlowNodeSerializer(many=True, read_only=True)

    class Meta:
        model = ApprovalFlow
        fields = [
            'id', 'name', 'description', 'is_active',
            'node_count', 'nodes', 'created_at', 'updated_at',
        ]

    def get_node_count(self, obj):
        return len(obj.nodes.all())


class FlowNodeWriteSerializer(serializers.Serializer):
    """节点入参（order 由节点在列表中的位置决定）。"""

    name = serializers.CharField(max_length=100)
    node_type = serializers.ChoiceField(choices=['user', 'role', 'auto', 'conditional'])
    user_id = serializers.IntegerField(required=False, allow_null=True)
    role_id = serializers.IntegerField(required=False, allow_null=True)
    condition_rules = serializers.JSONField(required=False, allow_null=True)
    timeout_days = serializers.IntegerField(required=False, min_value=0, default=7)
    comments_required = serializers.BooleanField(required=False, default=False)
    approval_mode = serializers.ChoiceField(
        choices=['single', 'any', 'all', 'ratio'], required=False, default='single')
    approval_ratio = serializers.DecimalField(
        max_digits=5, decimal_places=4, required=False, min_value=0, max_value=1)
    remind_days = serializers.IntegerField(required=False, min_value=0, default=0)

    def validate(self, attrs):
        node_type = attrs['node_type']
        if node_type == 'user':
            if not attrs.get('user_id'):
                raise serializers.ValidationError('指定用户节点必须设置 user_id')
            if not get_user_model().objects.filter(pk=attrs['user_id']).exists():
                raise serializers.ValidationError('指定用户不存在')
        if node_type == 'role':
            if not attrs.get('role_id'):
                raise serializers.ValidationError('角色节点必须设置 role_id')
            if not Role.objects.filter(pk=attrs['role_id']).exists():
                raise serializers.ValidationError('角色不存在')
        if node_type == 'conditional':
            attrs['condition_rules'] = validate_condition_dict(attrs.get('condition_rules'))
        if attrs.get('approval_mode') == 'ratio':
            ratio = attrs.get('approval_ratio')
            if ratio is None or ratio <= 0:
                raise serializers.ValidationError('按比例会签必须设置 approval_ratio（0~1）')
        return attrs


class FlowWriteSerializer(serializers.Serializer):
    """审批流创建/编辑：nodes 提供时整体替换（order 按数组顺序重排）。"""

    name = serializers.CharField(max_length=100)
    description = serializers.CharField(required=False, allow_blank=True, default='')
    is_active = serializers.BooleanField(required=False, default=True)
    nodes = FlowNodeWriteSerializer(many=True, required=False)


class WecomApprovalSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = WecomApprovalSetting
        fields = [
            'id', 'name', 'corp_id', 'agent_id', 'template_id',
            'callback_token', 'enabled', 'remark', 'created_at', 'updated_at',
        ]
        read_only_fields = ['callback_token', 'created_at', 'updated_at']


class WecomApprovalSyncSerializer(serializers.ModelSerializer):
    order_sn = serializers.SerializerMethodField()
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = WecomApprovalSync
        fields = [
            'id', 'record', 'order_sn', 'sp_no', 'action', 'action_display',
            'status', 'status_display', 'message', 'raw', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']

    def get_order_sn(self, obj):
        return getattr(obj.record, 'object_repr', '') or ''
