"""M3-8 营销战役与渠道序列化器。"""
from rest_framework import serializers

from .models import Campaign, Channel


class ChannelSerializer(serializers.ModelSerializer):
    channel_type_display = serializers.CharField(
        source='get_channel_type_display', read_only=True,
    )

    class Meta:
        model = Channel
        fields = [
            'id', 'code', 'name', 'channel_type', 'channel_type_display',
            'is_active', 'note', 'created_at', 'updated_at',
        ]


class ChannelWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    channel_type = serializers.ChoiceField(
        choices=Channel.Type.choices, required=False, default=Channel.Type.ONLINE,
    )
    is_active = serializers.BooleanField(required=False, default=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CampaignSerializer(serializers.ModelSerializer):
    channel_name = serializers.CharField(source='channel.name', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.CharField(
        source='created_by.username', read_only=True, default='',
    )

    class Meta:
        model = Campaign
        fields = [
            'id', 'code', 'name', 'channel', 'channel_name', 'status',
            'status_display', 'start_date', 'end_date', 'budget', 'actual_cost',
            'description', 'note', 'created_by', 'created_by_name',
            'created_at', 'updated_at',
        ]


class CampaignWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    channel_id = serializers.IntegerField(required=False, allow_null=True)
    status = serializers.ChoiceField(
        choices=Campaign.Status.choices, required=False, default=Campaign.Status.PLANNED,
    )
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    budget = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=0,
    )
    actual_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=0,
    )
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)