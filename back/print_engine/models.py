"""M4-5 打印引擎：配置化套打模板、归档（Spec §8.13）。

对标 Compiere `AD_PrintFormat(+Item)` / `AD_Archive`：
- `PrintFormat` + `PrintFormatItem` 描述表头字段与明细列（配置驱动，不写死模板）；
- 渲染层输出 PDF（ReportLab）/ HTML / Excel（openpyxl），支持条码与二维码；
- `PrintArchive` 保存单据 PDF 快照（FileField，可接默认 storage/OSS）。
"""
from django.conf import settings
from django.db import models


class PrintFormat(models.Model):
    """套打模板：一种单据类型可有多个模板，默认模板用于一键打印。"""

    class DocType(models.TextChoices):
        SALES_INVOICE = 'sales_invoice', '销售发票'
        PURCHASE_ORDER = 'purchase_order', '采购订单'
        DELIVERY_NOTE = 'delivery_note', '送货单'
        STOCK_COUNT = 'stock_count', '盘点单'
        PAYMENT_VOUCHER = 'payment_voucher', '收款凭证'
        DUNNING_LETTER = 'dunning_letter', '催收函'
        POS_RECEIPT = 'pos_receipt', 'POS 小票'
        GENERIC = 'generic', '通用单据'

    class PaperSize(models.TextChoices):
        A4 = 'A4', 'A4'
        A5 = 'A5', 'A5'
        R80 = 'R80', '80mm 热敏纸'

    class Orientation(models.TextChoices):
        PORTRAIT = 'portrait', '纵向'
        LANDSCAPE = 'landscape', '横向'

    code = models.CharField(max_length=50, unique=True, verbose_name='模板编码')
    name = models.CharField(max_length=100, verbose_name='模板名称')
    doc_type = models.CharField(
        max_length=30, choices=DocType.choices,
        default=DocType.GENERIC, verbose_name='单据类型',
    )
    title = models.CharField(max_length=100, blank=True, default='', verbose_name='标题')
    paper_size = models.CharField(
        max_length=10, choices=PaperSize.choices, default=PaperSize.A4,
        verbose_name='纸张',
    )
    orientation = models.CharField(
        max_length=10, choices=Orientation.choices, default=Orientation.PORTRAIT,
        verbose_name='方向',
    )
    show_barcode = models.BooleanField(default=True, verbose_name='显示条码')
    show_qrcode = models.BooleanField(default=True, verbose_name='显示二维码')
    footer_note = models.CharField(
        max_length=300, blank=True, default='', verbose_name='页脚说明',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    is_default = models.BooleanField(default=False, verbose_name='默认模板')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='print_formats_created', verbose_name='创建人',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '打印模板'
        verbose_name_plural = '打印模板'
        ordering = ['doc_type', '-is_default', 'id']

    def __str__(self):
        return f'{self.name}（{self.get_doc_type_display()}）'


class PrintFormatItem(models.Model):
    """模板字段：section=header 表头键值；section=line 明细列；section=footer 页脚。"""

    class Section(models.TextChoices):
        HEADER = 'header', '表头'
        LINE = 'line', '明细列'
        FOOTER = 'footer', '页脚'

    class ItemType(models.TextChoices):
        TEXT = 'text', '文本'
        AMOUNT = 'amount', '金额'
        DATE = 'date', '日期'
        BARCODE = 'barcode', '条码'
        QRCODE = 'qrcode', '二维码'
        DIVIDER = 'divider', '分隔线'

    class Align(models.TextChoices):
        LEFT = 'left', '左对齐'
        CENTER = 'center', '居中'
        RIGHT = 'right', '右对齐'

    format = models.ForeignKey(
        PrintFormat, on_delete=models.CASCADE,
        related_name='items', verbose_name='模板',
    )
    section = models.CharField(
        max_length=10, choices=Section.choices, default=Section.HEADER,
        verbose_name='区块',
    )
    seq = models.PositiveSmallIntegerField(default=1, verbose_name='顺序')
    label = models.CharField(max_length=50, verbose_name='标签')
    field = models.CharField(
        max_length=100, blank=True, default='', verbose_name='取值字段',
        help_text='表头取上下文键（支持 a.b），明细取行内键；条码/二维码取单据号',
    )
    item_type = models.CharField(
        max_length=10, choices=ItemType.choices, default=ItemType.TEXT,
        verbose_name='类型',
    )
    width_mm = models.DecimalField(
        max_digits=6, decimal_places=1, default=0, verbose_name='列宽(mm)',
        help_text='仅明细列使用；0 表示按剩余宽度均分',
    )
    align = models.CharField(
        max_length=10, choices=Align.choices, default=Align.LEFT, verbose_name='对齐',
    )
    font_size = models.PositiveSmallIntegerField(default=9, verbose_name='字号')
    bold = models.BooleanField(default=False, verbose_name='加粗')

    class Meta:
        verbose_name = '打印模板字段'
        verbose_name_plural = '打印模板字段'
        ordering = ['section', 'seq', 'id']

    def __str__(self):
        return f'{self.format.code} - {self.label}'


class PrintArchive(models.Model):
    """打印归档：保存已生成 PDF 快照（校验和用于防篡改核对）。"""

    format = models.ForeignKey(
        PrintFormat, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='archives', verbose_name='模板',
    )
    archive_no = models.CharField(
        max_length=50, unique=True, blank=True, default='', verbose_name='归档号',
    )
    doc_type = models.CharField(max_length=30, verbose_name='单据类型')
    object_id = models.PositiveIntegerField(verbose_name='单据 ID')
    doc_no = models.CharField(max_length=64, blank=True, default='', verbose_name='单据号')
    title = models.CharField(max_length=100, blank=True, default='', verbose_name='标题')
    file = models.FileField(
        upload_to='print_archive/%Y/%m', verbose_name='PDF 文件',
    )
    file_size = models.PositiveIntegerField(default=0, verbose_name='文件大小(字节)')
    checksum = models.CharField(max_length=64, blank=True, default='', verbose_name='SHA256')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='print_archives_created', verbose_name='打印人',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='打印时间')

    class Meta:
        verbose_name = '打印归档'
        verbose_name_plural = '打印归档'
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.archive_no} {self.doc_no}'
