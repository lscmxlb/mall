import re

from rest_framework import serializers

from .models import FormInput, FormInputData
from .schema import normalize_fields


class FormInputSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    form_type_display = serializers.CharField(source='get_form_type_display', read_only=True)

    class Meta:
        model = FormInput
        fields = '__all__'
        read_only_fields = ['submit_count', 'created_at', 'updated_at']

    def validate_form_code(self, value):
        if not re.match(r'^[A-Za-z][A-Za-z0-9_-]{1,49}$', value or ''):
            raise serializers.ValidationError('表单标识需以字母开头，仅含字母/数字/下划线/中划线，长度 2-50')
        return value

    def validate_fields(self, value):
        return normalize_fields(value)


class FormPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = FormInput
        fields = ['id', 'name', 'form_code', 'form_type', 'description', 'fields']


class FormInputDataSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    form_name = serializers.CharField(source='form.name', read_only=True)

    class Meta:
        model = FormInputData
        fields = '__all__'
        read_only_fields = ['created_at']
