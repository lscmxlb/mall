"""导入导出服务（M4-14）：CSV/Excel 解析、字段映射、三类目标写入、CSV 导出。"""
import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from .models import ImportFormat, ImportRun


class ImportFormatError(ValueError):
    """导入业务错误（校验/映射失败）。"""


PARTNER_TYPES = {
    '供应商': 'supplier', '客户': 'customer', '既供又客': 'both',
    '员工': 'employee', '员工/销售员': 'employee',
    'supplier': 'supplier', 'customer': 'customer', 'both': 'both',
    'employee': 'employee',
}
MATERIAL_TYPES = {
    '原材料': 'raw', '半成品': 'semi', '成品': 'finished',
    'raw': 'raw', 'semi': 'semi', 'finished': 'finished',
}


def _cell(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d')
    return str(value).strip()


def parse_table(fmt, *, text='', file_bytes=None):
    """按格式声明解析文件为 [{源列: 值}]，源列名取表头（无表头为 1 基序号）。"""
    if fmt.file_type == ImportFormat.FileType.XLSX:
        if not file_bytes:
            raise ImportFormatError('Excel 导入需上传文件')
        try:
            from openpyxl import load_workbook

            workbook = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
            sheet = workbook[workbook.sheetnames[0]]
            raw_rows = [[_cell(c) for c in row] for row in sheet.iter_rows(values_only=True)]
        except Exception as exc:  # noqa: BLE001 - 文件格式错误统一转业务错误
            raise ImportFormatError(f'Excel 解析失败：{exc}') from exc
    else:
        if not (text or '').strip():
            raise ImportFormatError('CSV 内容为空')
        decoded = text
        if isinstance(text, bytes):
            try:
                decoded = text.decode('utf-8-sig')
            except UnicodeDecodeError:
                decoded = text.decode('gbk', errors='replace')
        delimiter = (fmt.delimiter or ',')[0]
        raw_rows = [[_cell(c) for c in row] for row in csv.reader(io.StringIO(decoded), delimiter=delimiter)]
    raw_rows = [row for row in raw_rows if any(cell for cell in row)]
    if not raw_rows:
        raise ImportFormatError('文件没有数据行')
    if fmt.has_header:
        headers = [h or str(i + 1) for i, h in enumerate(raw_rows[0])]
        data_rows = raw_rows[1:]
    else:
        width = max(len(row) for row in raw_rows)
        headers = [str(i + 1) for i in range(width)]
        data_rows = raw_rows
    rows = []
    for raw in data_rows:
        row = {}
        for index, header in enumerate(headers):
            row[header] = raw[index] if index < len(raw) else ''
        rows.append(row)
    return rows


def _source_value(row, source):
    if isinstance(source, int) or str(source).isdigit():
        index = int(source) - 1
        if index < 0 or index >= len(row):
            return ''
        return list(row.values())[index]
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    return lowered.get(str(source).strip().lower(), '')


def map_row(fmt, row):
    """按 mapping/defaults 映射为 {目标字段: 值}；mapping 为空时按同名表头取值。"""
    data = {}
    for key, value in row.items():
        data[str(key).strip().lower()] = value
    mapped = {}
    if fmt.mapping:
        for target, source in fmt.mapping.items():
            mapped[str(target)] = _source_value(row, source)
    else:
        mapped = dict(data)
    for key, value in (fmt.defaults or {}).items():
        if not mapped.get(key):
            mapped[key] = value
    return mapped


def _require(data, *fields):
    missing = [f for f in fields if not str(data.get(f) or '').strip()]
    if missing:
        raise ImportFormatError(f'缺少必填字段：{",".join(missing)}')


def _decimal(value, label, default='0'):
    text = str(value or default).strip().replace(',', '').replace('¥', '')
    try:
        return Decimal(text or default)
    except InvalidOperation as exc:
        raise ImportFormatError(f'{label}格式不正确：{value}') from exc


def _int(value, label, default=0):
    text = str(value or default).strip()
    try:
        return int(Decimal(text or default))
    except InvalidOperation as exc:
        raise ImportFormatError(f'{label}格式不正确：{value}') from exc


def _import_partner(data):
    from partners.models import BusinessPartner

    _require(data, 'name')
    partner_type = PARTNER_TYPES.get(str(data.get('type') or 'supplier').strip())
    if partner_type is None:
        raise ImportFormatError(f'往来单位类型不合法：{data.get("type")}')
    code = str(data.get('code') or '').strip()
    values = {
        'name': str(data['name']).strip()[:100],
        'type': partner_type,
        'tax_no': str(data.get('tax_no') or '')[:50],
        'contact_person': str(data.get('contact_person') or '')[:50],
        'phone': str(data.get('phone') or '')[:30],
        'address': str(data.get('address') or '')[:300],
        'credit_days': _int(data.get('credit_days'), '账期'),
        'bank_name': str(data.get('bank_name') or '')[:100],
        'bank_account': str(data.get('bank_account') or '')[:50],
        'note': str(data.get('note') or '')[:300],
    }
    if code:
        partner, _ = BusinessPartner.objects.update_or_create(code=code, defaults=values)
    else:
        partner = BusinessPartner.objects.create(**values)
    return partner.code


def _import_product(data):
    from products.models import Product, Sku

    title = str(data.get('title') or data.get('name') or '').strip()
    if not title:
        raise ImportFormatError('缺少商品名称（title/name）')
    material_type = MATERIAL_TYPES.get(str(data.get('material_type') or 'finished').strip())
    if material_type is None:
        raise ImportFormatError(f'物料类型不合法：{data.get("material_type")}')
    product = Product.objects.create(
        title=title[:200], content=str(data.get('content') or ''),
        material_type=material_type,
    )
    sku_code = str(data.get('sku_code') or '').strip()
    sku = Sku(
        product=product, price=_decimal(data.get('price'), '价格'),
        cost=_decimal(data.get('cost'), '成本'),
    )
    if sku_code:
        sku.code = sku_code[:50]
    sku.save()
    return f'{product.id}/{sku.code}'


@transaction.atomic
def _import_opening_stock(data, run):
    from products.models import Sku
    from warehouse.models import Warehouse
    from warehouse.services import record_movement

    sku_code = str(data.get('sku_code') or '').strip()
    warehouse_code = str(data.get('warehouse_code') or '').strip()
    _require(data, 'sku_code', 'warehouse_code', 'quantity')
    sku = Sku.objects.filter(code=sku_code).first()
    if sku is None:
        raise ImportFormatError(f'SKU 不存在：{sku_code}')
    warehouse = Warehouse.objects.filter(code=warehouse_code).first()
    if warehouse is None:
        raise ImportFormatError(f'仓库不存在：{warehouse_code}')
    quantity = _int(data.get('quantity'), '数量', default='0')
    if quantity <= 0:
        raise ImportFormatError('期初数量必须大于 0')
    unit_cost = _decimal(data.get('unit_cost'), '单位成本', default='0')
    record_movement(
        sku, warehouse, 'opening', quantity=quantity,
        unit_cost=unit_cost, biz_ref=f'IMPORT-{run.id}',
        operator=run.created_by,
        remark=str(data.get('note') or '')[:200],
    )
    return sku.code


IMPORTERS = {
    ImportFormat.Target.PARTNER: _import_partner,
    ImportFormat.Target.PRODUCT: _import_product,
}


def run_import(fmt, *, text='', file_bytes=None, file_name='', operator=None):
    """执行一次导入：逐行提交（坏行回滚该行），返回 ImportRun。"""
    run = ImportRun.objects.create(
        format=fmt, file_name=(file_name or '')[:200], created_by=operator,
    )
    logs = []
    try:
        rows = parse_table(fmt, text=text, file_bytes=file_bytes)
    except ImportFormatError as exc:
        run.status = ImportRun.Status.FAILED
        run.error = str(exc)
        run.finished_at = timezone.now()
        run.save(update_fields=['status', 'error', 'finished_at'])
        return run

    run.total_rows = len(rows)
    for index, row in enumerate(rows, start=1):
        try:
            data = map_row(fmt, row)
            with transaction.atomic():
                if fmt.target == ImportFormat.Target.OPENING_STOCK:
                    reference = _import_opening_stock(data, run)
                else:
                    reference = IMPORTERS[fmt.target](data)
            run.success_rows += 1
            logs.append(f'{index}: OK {reference}')
        except Exception as exc:  # noqa: BLE001 - 逐行错误必须留痕继续
            run.failed_rows += 1
            logs.append(f'{index}: FAIL {exc}')
    run.log = '\n'.join(logs)[:20000]
    run.status = (
        ImportRun.Status.COMPLETED if run.success_rows else ImportRun.Status.FAILED
    )
    if run.failed_rows and not run.success_rows:
        run.error = '全部行导入失败，请检查映射与数据'
    run.finished_at = timezone.now()
    run.save(update_fields=[
        'total_rows', 'success_rows', 'failed_rows', 'log', 'status', 'error',
        'finished_at',
    ])
    return run


# ---------------------------------------------------------------------------
# 导出
# ---------------------------------------------------------------------------

EXPORT_TARGETS = {
    'partner': ('往来单位', [
        'code', 'name', 'type', 'tax_no', 'contact_person', 'phone',
        'address', 'credit_days', 'bank_name', 'bank_account', 'is_active',
    ]),
    'product': ('商品', [
        'product_title', 'sku_code', 'price', 'cost', 'material_type',
    ]),
    'stock': ('库存', [
        'warehouse_code', 'sku_code', 'product_title', 'quantity',
        'locked_quantity',
    ]),
}


def export_rows(target):
    """返回 (headers, rows)；目标的导出字段见 EXPORT_TARGETS。"""
    if target not in EXPORT_TARGETS:
        raise ImportFormatError(f'不支持的导出目标：{target}')
    _, headers = EXPORT_TARGETS[target]
    if target == 'partner':
        from partners.models import BusinessPartner

        rows = [
            [p.code, p.name, p.type, p.tax_no, p.contact_person, p.phone,
             p.address, p.credit_days, p.bank_name, p.bank_account,
             '1' if p.is_active else '0']
            for p in BusinessPartner.objects.order_by('code')
        ]
    elif target == 'product':
        from products.models import Sku

        rows = [
            [s.product.title, s.code, s.price, s.cost, s.product.material_type]
            for s in Sku.objects.select_related('product').order_by('product_id', 'id')
        ]
    else:
        from warehouse.models import WarehouseGoods

        rows = [
            [g.warehouse.code, g.sku.code, g.product.title, g.quantity, g.locked_quantity]
            for g in WarehouseGoods.objects.select_related(
                'warehouse', 'sku', 'product').order_by('warehouse_id', 'id')
        ]
    return headers, rows


def export_csv(target):
    headers, rows = export_rows(target)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue()


def format_stats():
    from django.db.models import Count, Sum

    status_rows = {
        row['status']: row['n']
        for row in ImportRun.objects.values('status').annotate(n=Count('id'))
    }
    totals = ImportRun.objects.aggregate(
        rows=Sum('total_rows'), ok=Sum('success_rows'), bad=Sum('failed_rows'))
    return {
        'formats': ImportFormat.objects.filter(is_active=True).count(),
        'runs': ImportRun.objects.count(),
        'by_status': status_rows,
        'total_rows': totals['rows'] or 0,
        'success_rows': totals['ok'] or 0,
        'failed_rows': totals['bad'] or 0,
    }
