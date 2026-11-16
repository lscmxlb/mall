"""CRM 序列化（M4-6）。"""
from rest_framework import serializers

from .models import (
    CRMActivity,
    CRMContract,
    Lead,
    LeadQualification,
    LeadSource,
    Opportunity,
    SalesStage,
)


class SalesStageSerializer(serializers.ModelSerializer):
    class Meta:
        model = SalesStage
        fields = '__all__'


class LeadSourceSerializer(serializers.ModelSerializer):
    channel_name = serializers.CharField(source='channel.name', read_only=True)

    class Meta:
        model = LeadSource
        fields = '__all__'


class LeadQualificationSerializer(serializers.ModelSerializer):
    qualified_by_name = serializers.CharField(
        source='qualified_by.username', read_only=True, default='',
    )

    class Meta:
        model = LeadQualification
        fields = '__all__'


class LeadSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    rating_display = serializers.CharField(source='get_rating_display', read_only=True)
    source_name = serializers.CharField(source='source.name', read_only=True, default='')
    campaign_name = serializers.CharField(source='campaign.name', read_only=True, default='')
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')
    qualification = LeadQualificationSerializer(read_only=True)
    opportunity_count = serializers.IntegerField(source='opportunities.count', read_only=True)

    class Meta:
        model = Lead
        fields = '__all__'


class LeadWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    contact_person = serializers.CharField(required=False, allow_blank=True, max_length=50)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=30)
    email = serializers.CharField(required=False, allow_blank=True, max_length=120)
    source_id = serializers.IntegerField(required=False, allow_null=True)
    campaign_id = serializers.IntegerField(required=False, allow_null=True)
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    rating = serializers.ChoiceField(choices=Lead.Rating.choices, required=False)
    estimated_value = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0,
    )
    owner_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class LeadQualifySerializer(serializers.Serializer):
    score = serializers.IntegerField(required=False, min_value=0, max_value=100)
    budget = serializers.BooleanField(required=False)
    authority = serializers.BooleanField(required=False)
    need = serializers.BooleanField(required=False)
    timing = serializers.BooleanField(required=False)
    qualified = serializers.BooleanField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=500)


class LeadConvertSerializer(serializers.Serializer):
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    opportunity_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    amount = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0,
    )
    stage_id = serializers.IntegerField(required=False, allow_null=True)
    owner_id = serializers.IntegerField(required=False, allow_null=True)


class OpportunitySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    stage_name = serializers.CharField(source='stage.name', read_only=True)
    stage_code = serializers.CharField(source='stage.code', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    lead_code = serializers.CharField(source='lead.code', read_only=True, default='')
    campaign_name = serializers.CharField(source='campaign.name', read_only=True, default='')
    channel_name = serializers.CharField(source='channel.name', read_only=True, default='')
    quotation_code = serializers.CharField(source='quotation.code', read_only=True, default='')
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')
    currency_code = serializers.CharField(source='currency.code', read_only=True, default='')

    class Meta:
        model = Opportunity
        fields = '__all__'


class OpportunityWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    partner_id = serializers.IntegerField()
    amount = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0,
    )
    stage_id = serializers.IntegerField(required=False, allow_null=True)
    lead_id = serializers.IntegerField(required=False, allow_null=True)
    campaign_id = serializers.IntegerField(required=False, allow_null=True)
    channel_id = serializers.IntegerField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    expected_close_date = serializers.DateField(required=False, allow_null=True)
    owner_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class OpportunityStageSerializer(serializers.Serializer):
    stage_id = serializers.IntegerField()


class OpportunityQuoteSerializer(serializers.Serializer):
    lines = serializers.ListField(child=serializers.DictField(), allow_empty=False)
    doc_date = serializers.DateField(required=False, allow_null=True)
    valid_until = serializers.DateField(required=False, allow_null=True)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    payment_term_id = serializers.IntegerField(required=False, allow_null=True)
    price_list_id = serializers.IntegerField(required=False, allow_null=True)
    salesperson_id = serializers.IntegerField(required=False, allow_null=True)
    warehouse_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CRMActivitySerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(
        source='get_activity_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    lead_code = serializers.CharField(source='lead.code', read_only=True, default='')
    opportunity_code = serializers.CharField(
        source='opportunity.code', read_only=True, default='')
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    assigned_to_name = serializers.CharField(
        source='assigned_to.username', read_only=True, default='')

    class Meta:
        model = CRMActivity
        fields = '__all__'


class CRMActivityWriteSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=150)
    activity_type = serializers.ChoiceField(
        choices=CRMActivity.Type.choices, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    lead_id = serializers.IntegerField(required=False, allow_null=True)
    opportunity_id = serializers.IntegerField(required=False, allow_null=True)
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    scheduled_at = serializers.DateTimeField(required=False, allow_null=True)


class ActivityCompleteSerializer(serializers.Serializer):
    outcome = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CRMContractSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    partner_name = serializers.CharField(source='partner.name', read_only=True)
    opportunity_code = serializers.CharField(
        source='opportunity.code', read_only=True, default='')
    quotation_code = serializers.CharField(source='quotation.code', read_only=True, default='')
    owner_name = serializers.CharField(source='owner.username', read_only=True, default='')
    currency_code = serializers.CharField(source='currency.code', read_only=True, default='')

    class Meta:
        model = CRMContract
        fields = '__all__'


class CRMContractWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    partner_id = serializers.IntegerField(required=False)
    amount = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0,
    )
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    signed_at = serializers.DateField(required=False, allow_null=True)
    opportunity_id = serializers.IntegerField(required=False, allow_null=True)
    quotation_id = serializers.IntegerField(required=False, allow_null=True)
    owner_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
