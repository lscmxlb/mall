from rest_framework import serializers
from .models import FormInput, FormInputData


class FormInputSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = FormInput
        fields = '__all__'
        read_only_fields = ['submit_count', 'created_at', 'updated_at']


class FormInputDataSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = FormInputData
        fields = '__all__'
        read_only_fields = ['created_at']


class FormSubmitSerializer(serializers.ModelSerializer):
    class Meta:
        model = FormInputData
        fields = ['data']
