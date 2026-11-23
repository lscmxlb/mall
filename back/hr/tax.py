"""个税服务：综合所得累计预扣法 + 七项专项附加扣除。

税率表按全年累计应纳税所得额适用综合所得税率：
≤36000 3%/0；≤144000 10%/2520；≤300000 20%/16920；≤420000 25%/31920；
≤660000 30%/52920；≤960000 35%/85920；以上 45%/181920。
"""
import re
from decimal import ROUND_HALF_UP, Decimal

from .models import EmployeeTaxProfile, PayrollLine

ZERO = Decimal('0.00')
MONEY = Decimal('0.01')

BRACKETS = (
    (Decimal('36000'), Decimal('0.03'), Decimal('0')),
    (Decimal('144000'), Decimal('0.10'), Decimal('2520')),
    (Decimal('300000'), Decimal('0.20'), Decimal('16920')),
    (Decimal('420000'), Decimal('0.25'), Decimal('31920')),
    (Decimal('660000'), Decimal('0.30'), Decimal('52920')),
    (Decimal('960000'), Decimal('0.35'), Decimal('85920')),
    (None, Decimal('0.45'), Decimal('181920')),
)
DEFAULT_THRESHOLD = Decimal('5000.00')


def _money(value):
    return Decimal(value or 0).quantize(MONEY, rounding=ROUND_HALF_UP)


def tax_for(cumulative_taxable):
    """按累计应纳税所得额计算累计应纳个税。"""
    taxable = Decimal(cumulative_taxable or 0)
    if taxable <= 0:
        return ZERO
    for ceiling, rate, quick in BRACKETS:
        if ceiling is None or taxable <= ceiling:
            return _money(taxable * rate - quick)
    return ZERO


def parse_period(period):
    text = (period or '').strip()
    if not re.fullmatch(r'\d{6}', text):
        raise ValueError('期间格式应为 YYYYMM')
    year, month = int(text[:4]), int(text[4:])
    if not 1 <= month <= 12:
        raise ValueError('期间月份不合法')
    return year, month, text


def profile_for(employee, create=False):
    profile = EmployeeTaxProfile.objects.filter(employee=employee).first()
    if profile is None and create:
        profile = EmployeeTaxProfile.objects.create(employee=employee)
    return profile


def prior_totals(employee_id, period):
    """本年度此前已完成薪资单的累计计税收入与累计已扣个税。"""
    year, _, _ = parse_period(period)
    rows = PayrollLine.objects.filter(
        employee_id=employee_id,
        payroll__period__startswith=str(year),
        payroll__period__lt=period,
        payroll__doc_status__in=('CO', 'IP'),
    ).values_list('taxable_income', 'tax_amount')
    taxable = ZERO
    withheld = ZERO
    for row_taxable, row_tax in rows:
        taxable += Decimal(row_taxable or 0)
        withheld += Decimal(row_tax or 0)
    return {'taxable_income': taxable, 'tax_amount': withheld}


def compute_iit(employee_id, period, taxable_income, *, profile=None):
    """累计预扣：本月应扣个税 = 累计应纳 − 此前累计已扣。"""
    year, month, _ = parse_period(period)
    profile = profile or profile_for(employee_id)
    threshold = Decimal(profile.tax_threshold or DEFAULT_THRESHOLD) if profile else DEFAULT_THRESHOLD
    special = Decimal(profile.monthly_special_deduction) if profile else ZERO
    prior = prior_totals(employee_id, period)

    cumulative_income = Decimal(prior['taxable_income'] or 0) + Decimal(taxable_income or 0)
    cumulative_threshold = threshold * month
    cumulative_special = special * month
    cumulative_taxable = cumulative_income - cumulative_threshold - cumulative_special
    if cumulative_taxable < 0:
        cumulative_taxable = ZERO
    cumulative_tax = tax_for(cumulative_taxable)
    tax_amount = max(ZERO, cumulative_tax - Decimal(prior['tax_amount'] or 0))
    if tax_amount < 0:
        tax_amount = ZERO
    return {
        'year': year,
        'month': month,
        'taxable_income': _money(taxable_income),
        'cumulative_income': _money(cumulative_income),
        'threshold_total': _money(cumulative_threshold),
        'special_deduction_total': _money(cumulative_special),
        'cumulative_taxable': _money(cumulative_taxable),
        'cumulative_tax': _money(cumulative_tax),
        'prior_tax': _money(prior['tax_amount']),
        'tax_amount': _money(tax_amount),
        'monthly_special_deduction': _money(special),
    }