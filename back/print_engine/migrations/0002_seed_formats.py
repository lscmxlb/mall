"""M4-5 预置套打模板（Spec §8.13）：销售发票/采购订单/送货单/盘点单/收款凭证/催收函/POS 小票。"""
from django.conf import settings
from django.db import migrations


DEFAULT_LINE_HEADER = [('line_no', '#', 10, 'center')]


def _line(seq, label, field, width=0, align='left'):
    return {
        'section': 'line', 'seq': seq, 'label': label, 'field': field,
        'item_type': 'text' if field not in ('unit_price', 'amount') else 'amount',
        'width_mm': width, 'align': align, 'font_size': 9, 'bold': False,
    }


def _header(seq, label, field):
    item_type = 'amount' if field in ('total_amount', 'amount', 'fee', 'interest') else 'text'
    return {
        'section': 'header', 'seq': seq, 'label': label, 'field': field,
        'item_type': item_type, 'width_mm': 0, 'align': 'left',
        'font_size': 9, 'bold': False,
    }


FORMATS = [
    {
        'code': 'sales_invoice',
        'name': '销售发票',
        'doc_type': 'sales_invoice',
        'title': '销售发票',
        'paper_size': 'A4',
        'is_default': True,
        'footer_note': '本发票由系统生成，请核对后盖章。',
        'items': [
            _header(1, '发票号', 'doc_no'),
            _header(2, '开票日期', 'doc_date'),
            _header(3, '客户', 'partner'),
            _header(4, '金额', 'total_amount'),
            _header(5, '状态', 'status'),
            _line(1, '#', 'line_no', 10, 'center'),
            _line(2, '品名', 'item'),
            _line(3, '规格', 'spec', 28),
            _line(4, '数量', 'quantity', 20, 'right'),
            _line(5, '单价', 'unit_price', 28, 'right'),
            _line(6, '金额', 'amount', 30, 'right'),
        ],
    },
    {
        'code': 'purchase_order',
        'name': '采购订单',
        'doc_type': 'purchase_order',
        'title': '采购订单',
        'paper_size': 'A4',
        'is_default': True,
        'footer_note': '请按约定日期送货至指定仓库。',
        'items': [
            _header(1, '采购单号', 'doc_no'),
            _header(2, '采购日期', 'doc_date'),
            _header(3, '供应商', 'partner'),
            _header(4, '收货仓库', 'warehouse'),
            _header(5, '采购金额', 'total_amount'),
            _line(1, '#', 'line_no', 10, 'center'),
            _line(2, '品名', 'item'),
            _line(3, '单位', 'spec', 20),
            _line(4, '数量', 'quantity', 20, 'right'),
            _line(5, '单价', 'unit_price', 26, 'right'),
            _line(6, '金额', 'amount', 30, 'right'),
        ],
    },
    {
        'code': 'delivery_note',
        'name': '送货单',
        'doc_type': 'delivery_note',
        'title': '送货单',
        'paper_size': 'A5',
        'is_default': True,
        'footer_note': '收货人签字：________________',
        'items': [
            _header(1, '单据号', 'doc_no'),
            _header(2, '日期', 'doc_date'),
            _header(3, '往来单位', 'partner'),
            _header(4, '仓库', 'warehouse'),
            _header(5, '单据类型', 'io_type'),
            _line(1, '#', 'line_no', 10, 'center'),
            _line(2, '品名', 'item'),
            _line(3, '批次', 'spec', 24),
            _line(4, '数量', 'quantity', 18, 'right'),
            _line(5, '金额', 'amount', 24, 'right'),
        ],
    },
    {
        'code': 'stock_count',
        'name': '盘点单',
        'doc_type': 'stock_count',
        'title': '盘点单',
        'paper_size': 'A4',
        'is_default': True,
        'footer_note': '盘点人：____________  复核人：____________',
        'items': [
            _header(1, '盘点单号', 'doc_no'),
            _header(2, '盘点日期', 'doc_date'),
            _header(3, '仓库', 'warehouse'),
            _header(4, '状态', 'status'),
            _line(1, '#', 'line_no', 10, 'center'),
            _line(2, '商品', 'item'),
            _line(3, '库位', 'spec', 24),
            _line(4, '实盘数量', 'quantity', 22, 'right'),
            _line(5, '单位成本', 'unit_price', 26, 'right'),
            _line(6, '差异', 'amount', 20, 'right'),
        ],
    },
    {
        'code': 'payment_voucher',
        'name': '收款凭证',
        'doc_type': 'payment_voucher',
        'title': '收款凭证',
        'paper_size': 'A5',
        'is_default': True,
        'footer_note': '收款人：____________  审核：____________',
        'items': [
            _header(1, '凭证号', 'doc_no'),
            _header(2, '日期', 'doc_date'),
            _header(3, '往来单位', 'partner'),
            _header(4, '方向', 'direction'),
            _header(5, '金额', 'amount'),
            _header(6, '结算方式', 'method'),
            _header(7, '外部流水号', 'reference'),
        ],
    },
    {
        'code': 'dunning_letter',
        'name': '催收函',
        'doc_type': 'dunning_letter',
        'title': '催收函',
        'paper_size': 'A4',
        'is_default': True,
        'footer_note': '如已付款请忽略本函，并联系财务核销。',
        'items': [
            _header(1, '批次号', 'doc_no'),
            _header(2, '执行日期', 'doc_date'),
            _header(3, '账龄截止日', 'as_of_date'),
            _header(4, '催收级别', 'level'),
            _header(5, '催收金额', 'amount'),
            _header(6, '催收费用', 'fee'),
            _header(7, '逾期利息', 'interest'),
            _line(1, '#', 'line_no', 10, 'center'),
            _line(2, '往来单位', 'item'),
            _line(3, '应收单号', 'spec', 32),
            _line(4, '逾期天数', 'quantity', 18, 'right'),
            _line(5, '未结金额', 'unit_price', 28, 'right'),
            _line(6, '费用/利息', 'amount', 26, 'right'),
        ],
    },
    {
        'code': 'pos_receipt',
        'name': 'POS 小票',
        'doc_type': 'pos_receipt',
        'title': '销售小票',
        'paper_size': 'R80',
        'is_default': True,
        'footer_note': '谢谢惠顾，欢迎再次光临！',
        'items': [
            _header(1, '小票号', 'doc_no'),
            _header(2, '日期', 'doc_date'),
            _header(3, '客户', 'partner'),
            _header(4, '合计', 'amount'),
            _line(1, '#', 'line_no', 8, 'center'),
            _line(2, '品名', 'item'),
            _line(3, '数量', 'quantity', 12, 'right'),
            _line(4, '单价', 'unit_price', 16, 'right'),
            _line(5, '金额', 'amount', 18, 'right'),
        ],
    },
]


def seed_formats(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    PrintFormat = apps.get_model('print_engine', 'PrintFormat')
    PrintFormatItem = apps.get_model('print_engine', 'PrintFormatItem')
    for row in FORMATS:
        data = dict(row)
        items = data.pop('items')
        fmt, _ = PrintFormat.objects.update_or_create(
            code=data['code'],
            defaults={
                'name': data['name'],
                'doc_type': data['doc_type'],
                'title': data['title'],
                'paper_size': data['paper_size'],
                'orientation': 'portrait',
                'show_barcode': True,
                'show_qrcode': True,
                'footer_note': data['footer_note'],
                'is_active': True,
                'is_default': data['is_default'],
            },
        )
        PrintFormatItem.objects.filter(format=fmt).delete()
        for item in items:
            PrintFormatItem.objects.create(format=fmt, **item)


def unseed_formats(apps, schema_editor):
    if schema_editor.connection.alias == settings.CONTROL_DB_ALIAS:
        return
    PrintFormat = apps.get_model('print_engine', 'PrintFormat')
    PrintFormat.objects.filter(code__in=[row['code'] for row in FORMATS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('print_engine', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_formats, unseed_formats),
    ]
