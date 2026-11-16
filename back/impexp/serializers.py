"""导入导出序列化（M4-14）。"""
from rest_framework import serializers

from .models import ImportFormat, ImportRun


class ImportFormatSerializer(serializers.ModelSerializer):
    target_display = serializers.CharField(source='get_target_display', read_only=True)
    file_type_display = serializers.CharField(source='get_file_type_display', read_only=True)

    class Meta:
        model = ImportFormat
        fields = [
            'id', 'code', 'name', 'target', 'target_display', 'file_type',
            'file_type_display', 'delimiter', 'has_header', 'mapping', 'defaults',
            'description', 'is_active', 'created_at', 'updated_at',
        ]


class ImportFormatWriteSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=50)
    name = serializers.CharField(max_length=100)
    target = serializers.ChoiceField(choices=ImportFormat.Target.choices)
    file_type = serializers.ChoiceField(
        choices=ImportFormat.FileType.choices, required=False)
    delimiter = serializers.CharField(max_length=5, required=False, allow_blank=True)
    has_header = serializers.BooleanField(required=False)
    mapping = serializers.DictField(required=False)
    defaults = serializers.DictField(required=False)
    description = serializers.CharField(
        max_length=300, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class ImportRunSerializer(serializers.ModelSerializer):
    format_code = serializers.CharField(source='format.code', read_only=True)
    format_name = serializers.CharField(source='format.name', read_only=True)
    target = serializers.CharField(source='format.target', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ImportRun
        fields = [
            'id', 'format', 'format_code', 'format_name', 'target', 'status',
            'status_display', 'file_name', 'total_rows', 'success_rows',
            'failed_rows', 'log', 'error', 'created_by', 'created_by_name',
            'started_at', 'finished_at',
        ]

    def get_created_by_name(self, obj):
        if obj.created_by is None:
            return ''
        return obj.created_by.get_full_name() or obj.created_by.username


class ImportRunWriteSerializer(serializers.Serializer):
    format_id = serializers.IntegerField()
    file_name = serializers.CharField(
        max_length=200, required=False, allow_blank=True)
    text = serializers.CharField(required=False, allow_blank=True)
