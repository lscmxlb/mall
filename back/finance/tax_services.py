"""税种 / 发票税额行 / 税务申报（spec §5.7）。"""
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from accounting.models import Invoice
from common_doc.doc_status import Posted

from .models import InvoiceTax, TaxDeclaration, TaxDeclarationLine


class TaxError(ValueError):
    pass


def sync_invoice_taxes(invoice):
    """按税种+税率重建发票税额行（过账幂等；冲销时删除）。"""
    InvoiceTax.objects.filter(invoice=invoice).delete()
    if invoice.direction not in (Invoice.Direction.SALES, Invoice.Direction.PURCHASE):
        return []
    groups = {}
    lines = invoice.lines.select_related('product__tax_rate').order_by('line_no', 'id')
    # 红字（退货）发票的税额行取负，申报汇总才能正确抵减销项/进项
    sign = Decimal('-1') if invoice.is_return else Decimal('1')
    for line in lines:
        tax = line.product.tax_rate if line.product_id else None
        key = (tax.pk if tax else None, Decimal(line.tax_rate))
        base, amount = groups.get(key, (Decimal('0'), Decimal('0')))
        groups[key] = (base + line.net_amount * sign, amount + line.tax_amount * sign)

    rows = []
    for (tax_id, rate), (base, amount) in groups.items():
        rows.append(InvoiceTax(
            invoice=invoice, tax_id=tax_id, rate=rate,
            base_amount=base, tax_amount=amount,
        ))
    if rows:
        InvoiceTax.objects.bulk_create(rows)
    return rows


def remove_invoice_taxes(invoice):
    return InvoiceTax.objects.filter(invoice=invoice).delete()


def _direction_for(declaration_type):
    if declaration_type == TaxDeclaration.Type.OUTPUT:
        return Invoice.Direction.SALES
    if declaration_type == TaxDeclaration.Type.INPUT:
        return Invoice.Direction.PURCHASE
    raise TaxError('申报类型必须是销项或进项')


@transaction.atomic
def generate_tax_declaration(period, declaration_type, *, operator=None, note=''):
    """按期间汇总已过账发票税额，重建申报单（已申报不可重算）。"""
    direction = _direction_for(declaration_type)
    declaration = TaxDeclaration.objects.select_for_update().filter(
        period=period, declaration_type=declaration_type,
    ).first()
    if declaration is not None and declaration.status == TaxDeclaration.Status.FILED:
        raise TaxError('该期间申报已完成，不能重新生成')

    rows = (
        InvoiceTax.objects.filter(
            invoice__period=period,
            invoice__direction=direction,
            invoice__posted=Posted.POSTED,
        )
        .values('tax_id', 'rate')
        .annotate(base_amount=Sum('base_amount'), tax_amount=Sum('tax_amount'))
        .order_by('rate')
    )
    if declaration is None:
        declaration = TaxDeclaration.objects.create(
            period=period, declaration_type=declaration_type, created_by=operator,
        )
    else:
        declaration.lines.all().delete()

    total_base = total_tax = Decimal('0')
    for row in rows:
        TaxDeclarationLine.objects.create(
            declaration=declaration,
            tax_id=row['tax_id'],
            rate=row['rate'],
            base_amount=row['base_amount'] or 0,
            tax_amount=row['tax_amount'] or 0,
        )
        total_base += row['base_amount'] or 0
        total_tax += row['tax_amount'] or 0
    declaration.taxable_amount = total_base
    declaration.tax_amount = total_tax
    declaration.note = note or ''
    declaration.save(update_fields=['taxable_amount', 'tax_amount', 'note', 'updated_at'])
    return declaration


@transaction.atomic
def file_tax_declaration(declaration, operator=None, note=''):
    declaration = TaxDeclaration.objects.select_for_update().get(pk=declaration.pk)
    if declaration.status == TaxDeclaration.Status.FILED:
        raise TaxError('该申报单已申报')
    if not declaration.lines.exists():
        raise TaxError('申报单没有税额明细，不能申报')
    declaration.status = TaxDeclaration.Status.FILED
    declaration.filed_at = timezone.now()
    if note:
        declaration.note = note
    declaration.save(update_fields=['status', 'filed_at', 'note', 'updated_at'])
    return declaration


def period_tax_summary(period):
    """期间增值税应纳：销项税额 - 进项税额（按已生成申报单汇总）。"""
    output = TaxDeclaration.objects.filter(
        period=period, declaration_type=TaxDeclaration.Type.OUTPUT,
    ).aggregate(total=Sum('tax_amount'))['total'] or Decimal('0')
    tax_input = TaxDeclaration.objects.filter(
        period=period, declaration_type=TaxDeclaration.Type.INPUT,
    ).aggregate(total=Sum('tax_amount'))['total'] or Decimal('0')
    return {
        'output_tax': output,
        'input_tax': tax_input,
        'payable_tax': output - tax_input,
    }
