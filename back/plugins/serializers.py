from rest_framework import serializers
from .models import Plugin


class PluginSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    plugin_type_display = serializers.CharField(source='get_plugin_type_display', read_only=True)

    class Meta:
        model = Plugin
        fields = '__all__'
        read_only_fields = ['installed_at', 'created_at', 'updated_at']


class PluginInstallSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plugin
        fields = ['config']
