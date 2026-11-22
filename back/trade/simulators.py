"""M6-6 T6 地磅模拟联调：内置 HTTP 中间件模拟适配器。

设备 `adapter_code` 设为 `simulator` 后，`services.poll_weighbridge` 会从
本模块的进程内队列读取预置磅单，用于联调预演（callback / poll / manual
三条入口均可通过 `weighbridge/simulate/` 驱动），不接真实厂商设备。

队列只存在于进程内，重启即清空；生产环境应把 `TRADE_WEIGH_SIMULATOR_ENABLED`
关闭，模拟入口会直接拒绝。
"""
from collections import deque
from decimal import Decimal, InvalidOperation
from threading import Lock

from django.utils import timezone

from common_doc.integrations import (
    IntegrationError,
    WeighTicket as WeighSnapshot,
    register_weighbridge_adapter,
)

HISTORY_LIMIT = 50


class SimulatedWeighbridgeAdapter:
    """读取进程内队列的地磅适配器，兼作模拟联调状态面板。"""

    def __init__(self):
        self._lock = Lock()
        self._devices = {}
        self._history = deque(maxlen=HISTORY_LIMIT)
        self._last_error = ''

    # -- 内部 ---------------------------------------------------------------
    def _device_state(self, device_code):
        code = (device_code or '').strip()
        if not code:
            raise ValueError('设备编码不能为空')
        state = self._devices.get(code)
        if state is None:
            state = {
                'queue': deque(),
                'pushed': 0,
                'read': 0,
                'last_pushed_at': None,
                'last_read_at': None,
            }
            self._devices[code] = state
        return state

    def _record(self, action, device_code, ticket_no='', **extra):
        row = {
            'action': action,
            'device_code': device_code,
            'ticket_no': ticket_no,
            'at': timezone.now().isoformat(),
        }
        row.update(extra)
        self._history.append(row)

    # -- 模拟推送 -----------------------------------------------------------
    def push(self, *, device_code, gross_weight=None, tare_weight=None,
             ticket_no='', weighed_at=None, extra=None):
        """把一张磅单放入设备队列，等待 poll 读取。返回快照。

        毛重/皮重可分批推送：只给毛重表示进场过磅，再给皮重表示出场过磅。
        """
        code = (device_code or '').strip()
        if not code:
            raise ValueError('设备编码不能为空')
        if gross_weight in (None, '') and tare_weight in (None, ''):
            raise ValueError('毛重与皮重不能同时为空')
        try:
            gross = (Decimal(str(gross_weight))
                     if gross_weight not in (None, '') else None)
            tare = (Decimal(str(tare_weight))
                    if tare_weight not in (None, '') else None)
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError('毛重/皮重必须是数字')
        if gross is not None and gross <= 0:
            raise ValueError('毛重必须大于 0')
        if tare is not None and tare < 0:
            raise ValueError('皮重不能为负')
        if gross is not None and tare is not None and tare >= gross:
            raise ValueError('净重必须大于 0（毛重须大于皮重）')
        with self._lock:
            state = self._device_state(code)
            ticket_no = ticket_no or f'SIM-{code}-{state["pushed"] + 1:04d}'
            snapshot = WeighSnapshot(
                device_code=code, gross_weight=gross, tare_weight=tare,
                ticket_no=ticket_no, weighed_at=weighed_at or timezone.now(),
                extra=dict(extra or {}),
            )
            state['queue'].append(snapshot)
            state['pushed'] += 1
            state['last_pushed_at'] = timezone.now().isoformat()
            self._record(
                'push', code, ticket_no,
                gross_weight=str(gross) if gross is not None else None,
                tare_weight=str(tare) if tare is not None else None,
            )
            return snapshot

    # -- 适配器协议 ---------------------------------------------------------
    def read_ticket(self, *, device_code, ticket_no='', **kwargs):
        code = (device_code or '').strip()
        with self._lock:
            state = self._devices.get(code)
            if state is None or not state['queue']:
                self._last_error = f'模拟地磅 {code or "default"} 队列为空'
                raise IntegrationError(
                    f'模拟地磅 {code or "default"} 队列为空，请先推送磅单（simulate）',
                )
            snapshot = None
            if ticket_no:
                for index, item in enumerate(state['queue']):
                    if item.ticket_no == ticket_no:
                        snapshot = item
                        del state['queue'][index]
                        break
            if snapshot is None:
                snapshot = state['queue'].popleft()
            state['read'] += 1
            state['last_read_at'] = timezone.now().isoformat()
            self._last_error = ''
            self._record('read', code, snapshot.ticket_no)
            return snapshot

    # -- 状态面板 -----------------------------------------------------------
    def queued_for(self, device_code):
        with self._lock:
            state = self._devices.get((device_code or '').strip())
            return len(state['queue']) if state is not None else 0

    def health(self):
        with self._lock:
            devices = {}
            total_queued = total_pushed = total_read = 0
            for code, state in sorted(self._devices.items()):
                devices[code] = {
                    'queued': len(state['queue']),
                    'pushed': state['pushed'],
                    'read': state['read'],
                    'last_pushed_at': state['last_pushed_at'],
                    'last_read_at': state['last_read_at'],
                }
                total_queued += len(state['queue'])
                total_pushed += state['pushed']
                total_read += state['read']
            return {
                'adapter': 'simulator',
                'status': 'ok',
                'queued': total_queued,
                'pushed': total_pushed,
                'read': total_read,
                'last_error': self._last_error,
                'devices': devices,
                'recent': list(self._history),
            }

    def clear(self, device_code=None):
        """清空队列与统计（测试/E2E 收尾使用）。"""
        with self._lock:
            if device_code is None:
                self._devices.clear()
                self._history.clear()
                self._last_error = ''
                return
            self._devices.pop((device_code or '').strip(), None)


simulator = SimulatedWeighbridgeAdapter()
register_weighbridge_adapter('simulator', simulator)
