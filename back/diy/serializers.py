from rest_framework import serializers

from .components import CODE_RE, normalize_components
from .models import DiyPage
from .sanitizer import is_safe_url


class DiyPageSerializer(serializers.ModelSerializer):
    page_type_display = serializers.CharField(source='get_page_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    component_count = serializers.SerializerMethodField()
    published_component_count = serializers.SerializerMethodField()

    class Meta:
        model = DiyPage
        fields = [
            'id', 'name', 'page_code', 'page_type', 'page_type_display',
            'components', 'published_components', 'component_count',
            'published_component_count', 'status', 'status_display',
            'preview_image', 'publish_at', 'sort_order', 'created_at', 'updated_at',
        ]
        read_only_fields = ['status', 'published_components', 'publish_at', 'created_at', 'updated_at']

    def get_component_count(self, obj):
        return len(obj.components or [])

    def get_published_component_count(self, obj):
        return len(obj.published_components or [])

    def validate_page_code(self, value):
        if not CODE_RE.match(value or ''):
            raise serializers.ValidationError('页面标识需以字母开头，仅含字母/数字/下划线/中划线，长度 2-50')
        return value

    def validate_preview_image(self, value):
        if value and not is_safe_url(value):
            raise serializers.ValidationError('封面图地址不合法')
        return value

    def validate_components(self, value):
        return normalize_components(value)
