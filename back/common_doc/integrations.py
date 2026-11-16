"""外部系统集成协议与注册表（BULK_TRADE_SPEC §7 R5 预留）。

M3 只提供协议、注册表与空实现，不接任何设备：

- `WeighbridgeAdapter`：地磅/过磅单读取，返回毛重/皮重/净重；
- `FreightCalculator`：运费计算（下一期按运距/吨公里/包干价扩展）；
- `QualityPolicy`：质量扣罚/升贴水规则；
- `PriceIndexProvider`：价格指数取值（现货/长协/竞拍定价）。

下一期 trade app 按厂商或业务策略注册实现；业务代码只依赖注册表。
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable


class IntegrationError(Exception):
    """集成不可用或返回非法数据。"""


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class WeighTicket:
    """过磅单快照（重量单位与商品计价单位一致，通常为吨或千克）。"""

    device_code: str
    gross_weight: Decimal
    tare_weight: Decimal
    ticket_no: str = ''
    weighed_at: Any = None
    extra: dict = field(default_factory=dict)

    @property
    def net_weight(self):
        net = Decimal(self.gross_weight) - Decimal(self.tare_weight)
        if net < 0:
            raise IntegrationError('过磅净重不能为负（毛重小于皮重）')
        return net


@dataclass(frozen=True)
class QualityVerdict:
    """质量判定结果：扣罚/升贴水金额 + 等级，金额正数为加价、负数为扣罚。"""

    adjustment_amount: Decimal = Decimal('0')
    quality_grade: str = ''
    passed: bool = True
    notes: str = ''


# ---------------------------------------------------------------------------
# 协议
# ---------------------------------------------------------------------------

@runtime_checkable
class WeighbridgeAdapter(Protocol):
    def read_ticket(self, *, device_code, ticket_no='', **kwargs) -> WeighTicket:
        ...


@runtime_checkable
class FreightCalculator(Protocol):
    def calculate(self, *, qty, distance_km=Decimal('0'), **kwargs) -> Decimal:
        ...


@runtime_checkable
class QualityPolicy(Protocol):
    def evaluate(self, *, qty, unit_price, metrics=None, **kwargs) -> QualityVerdict:
        ...


@runtime_checkable
class PriceIndexProvider(Protocol):
    def get_index(self, index_code, *, on_date, **kwargs) -> Decimal:
        ...


# ---------------------------------------------------------------------------
# 注册表
# ---------------------------------------------------------------------------

WEIGHBRIDGE_ADAPTERS = {}
FREIGHT_CALCULATORS = {}
QUALITY_POLICIES = {}
PRICE_INDEX_PROVIDERS = {}


def _register(registry, code, implementation, method, label):
    code = (code or '').strip()
    if not code:
        raise ValueError(f'{label}编码不能为空')
    if not callable(getattr(implementation, method, None)):
        raise TypeError(f'{label}实现必须提供 {method}() 方法')
    registry[code] = implementation
    return implementation


def register_weighbridge_adapter(code, adapter):
    return _register(WEIGHBRIDGE_ADAPTERS, code, adapter, 'read_ticket', '地磅适配器')


def register_freight_calculator(code, calculator):
    return _register(FREIGHT_CALCULATORS, code, calculator, 'calculate', '运费计算器')


def register_quality_policy(code, policy):
    return _register(QUALITY_POLICIES, code, policy, 'evaluate', '质量策略')


def register_price_index_provider(code, provider):
    return _register(PRICE_INDEX_PROVIDERS, code, provider, 'get_index', '价格指数源')


def get_weighbridge_adapter(code='default'):
    return _get(WEIGHBRIDGE_ADAPTERS, code, '地磅适配器')


def get_freight_calculator(code='default'):
    return _get(FREIGHT_CALCULATORS, code, '运费计算器')


def get_quality_policy(code='default'):
    return _get(QUALITY_POLICIES, code, '质量策略')


def get_price_index_provider(code='default'):
    return _get(PRICE_INDEX_PROVIDERS, code, '价格指数源')


def _get(registry, code, label):
    implementation = registry.get((code or 'default').strip())
    if implementation is None:
        raise IntegrationError(f'未注册{label}：{code or "default"}')
    return implementation


# ---------------------------------------------------------------------------
# 空实现：本期默认可用，保证调用路径可预演
# ---------------------------------------------------------------------------

class NoopWeighbridgeAdapter:
    def read_ticket(self, *, device_code, ticket_no='', **kwargs):
        raise IntegrationError('未接入地磅系统（预留接口，下一期接厂商设备）')


class NoopFreightCalculator:
    def calculate(self, *, qty, distance_km=Decimal('0'), **kwargs):
        return Decimal('0')


class NoopQualityPolicy:
    def evaluate(self, *, qty, unit_price, metrics=None, **kwargs):
        return QualityVerdict()


class NoopPriceIndexProvider:
    def get_index(self, index_code, *, on_date, **kwargs):
        raise IntegrationError('未配置价格指数来源（预留接口）')


register_weighbridge_adapter('default', NoopWeighbridgeAdapter())
register_freight_calculator('default', NoopFreightCalculator())
register_quality_policy('default', NoopQualityPolicy())
register_price_index_provider('default', NoopPriceIndexProvider())
