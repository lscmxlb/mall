"""打印引擎序列化器（M4-5）。"""
from rest_framework import serializers

from .models import PrintArchive, PrintFormat, PrintFormatItem


class PrintFormatItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PrintFormatItem
        fields = [
            'id', 'section', 'seq', 'label', 'field', 'item_type',
            'width_mm', 'align', 'font_size', 'bold',
        ]


class PrintFormatSerializer(serializers.ModelSerializer):
    doc_type_display = serializers.CharField(source='get_doc_type_display', read_only=True)
    paper_size_display = serializers.CharField(source='get_paper_size_display', read_only=True)
    items = PrintFormatItemSerializer(many=True, read_only=True)

    class Meta:
        model = PrintFormat
        fields = [
            'id', 'code', 'name', 'doc_type', 'doc_type_display', 'title',
            'paper_size', 'paper_size_display', 'orientation',
            'show_barcode', 'show_qrcode', 'footer_note',
            'is_active', 'is_default', 'items', 'created_at', 'updated_at',
        ]


class PrintFormatItemWriteSerializer(serializers.Serializer):
    section = serializers.ChoiceField(choices=['header', 'line', 'footer'], default='header')
    seq = serializers.IntegerField(required=False, min_value=1, default=1)
    label = serializers.CharField(max_length=50)
    field = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    item_type = serializers.ChoiceField(
        choices=['text', 'amount', 'date', 'barcode', 'qrcode', 'divider'], default='text',
    )
    width_mm = serializers.DecimalField(
        max_digits=6, decimal_places=1, required=False, default=0,
    )
    align = serializers.ChoiceField(choices=['left', 'center', 'right'], default='left')
    font_size = serializers.IntegerField(required=False, min_value=6, max_value=24, default=9)
    bold = serializers.BooleanField(required=False, default=False)


class PrintFormatWriteSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=50)
    name = serializers.CharField(max_length=100)
    doc_type = serializers.ChoiceField(choices=PrintFormat.DocType.choices)
    title = serializers.CharField(max_length=100, required=False, allow_blank=True, default='')
    paper_size = serializers.ChoiceField(choices=PrintFormat.PaperSize.choices, default='A4')
    orientation = serializers.ChoiceField(choices=PrintFormat.Orientation.choices, default='portrait')
    show_barcode = serializers.BooleanField(required=False, default=True)
    show_qrcode = serializers.BooleanField(required=False, default=True)
    footer_note = serializers.CharField(max_length=300, required=False, allow_blank=True, default='')
    is_active = serializers.BooleanField(required=False, default=True)
    is_default = serializers.BooleanField(required=False, default=False)
    items = PrintFormatItemWriteSerializer(many=True, required=False)


class PrintArchiveSerializer(serializers.ModelSerializer):
    format_name = serializers.CharField(source='format.name', read_only=True, default='')
    file_url = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = PrintArchive
        fields = [
            'id', 'archive_no', 'format', 'format_name', 'doc_type',
            'object_id', 'doc_no', 'title', 'file_url', 'file_size',
            'checksum', 'created_by_name', 'created_at',
        ]

    def get_file_url(self, obj):
        if not obj.file:
            return ''
        request = self.context.get('request')
        url = obj.file.url
        return request.build_absolute_uri(url) if request else url

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''
