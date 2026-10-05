from rest_framework import serializers

from .models import BusinessPartner


class BusinessPartnerSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = BusinessPartner
        fields = [
            'id', 'type', 'type_display', 'code', 'name', 'tax_no', 'contact_person',
            'phone', 'address', 'credit_days', 'bank_name', 'bank_account',
            'is_active', 'note', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']
