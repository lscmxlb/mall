"""大鸿签电子签插件适配器（PLG-5）：电子合同签署（租户自有模式）。

- invoke：create_contract（创建签署合同）、query_contract（查状态）、revoke_contract（撤销）；
- callback：SIGN_COMPLETED → 合同落「已签署」、SIGN_REVOKED / SIGN_FAILED → 对应状态；
- 调试规则：DEBUG/TESTING 下确定性 mock（contract_no 前缀 mock_ehq_、签署页 mock.ehqsign.local），
  生产（DEBUG=False）一律真实调用大鸿签网关（settings.EHQSIGN_GATEWAY 可覆盖）。
"""
import json

from .. import ehqsign
from ..protocol import PluginAdapter, ServicePluginError, debug_fallback_enabled, register_plugin
from ..services import tenant_config

MOCK_CONTRACT_PREFIX = 'mock_ehq_'
MOCK_SIGN_URL_PREFIX = 'https://mock.ehqsign.local/sign/'


@register_plugin
class EhqSignAdapter(PluginAdapter):
    code = 'ehq_sign'

    # ------------------------------------------------------------------
    # invoke 分发
    # ------------------------------------------------------------------

    def invoke(self, tenant_plugin, action, payload, config=None):
        config = config or {}
        if action == 'create_contract':
            return self._create_contract(payload, config)
        if action == 'query_contract':
            return self._query_contract(payload, config)
        if action == 'revoke_contract':
            return self._revoke_contract(payload, config)
        raise ServicePluginError(f'大鸿签插件不支持操作：{action}')

    def _credentials(self, config):
        return (config.get('app_id') or '').strip(), (config.get('app_secret') or '').strip()

    # ------------------------------------------------------------------
    # 主动调用
    # ------------------------------------------------------------------

    def _create_contract(self, payload, config):
        order_no = (payload.get('order_no') or '').strip()
        title = (payload.get('title') or '').strip()
        signer_name = (payload.get('signer_name') or '').strip()
        signer_phone = (payload.get('signer_phone') or '').strip()
        if not order_no or not title or not signer_name or not signer_phone:
            raise ServicePluginError('创建合同参数不完整（order_no / title / signer_name / signer_phone）')

        if debug_fallback_enabled():
            contract_no = f'{MOCK_CONTRACT_PREFIX}{order_no}'
            return {
                'contract_no': contract_no,
                'sign_url': f'{MOCK_SIGN_URL_PREFIX}{contract_no}',
                'status': 'signing',
                'debug': True,
            }

        app_id, app_secret = self._credentials(config)
        data = ehqsign.create_contract(
            app_id=app_id, app_secret=app_secret,
            title=title, order_no=order_no,
            signer_name=signer_name, signer_phone=signer_phone,
            notify_url=payload.get('notify_url') or '',
        )
        return {
            'contract_no': data.get('contract_no') or '',
            'sign_url': data.get('sign_url') or '',
            'status': data.get('status') or 'signing',
            'debug': False,
        }

    def _query_contract(self, payload, config):
        contract_no = (payload.get('contract_no') or '').strip()
        if not contract_no:
            raise ServicePluginError('查询参数不完整（contract_no）')
        if debug_fallback_enabled():
            return {
                'contract_no': contract_no,
                'status': 'signing',
                'sign_url': f'{MOCK_SIGN_URL_PREFIX}{contract_no}',
                'signed_at': '',
                'debug': True,
            }
        app_id, app_secret = self._credentials(config)
        data = ehqsign.query_contract(app_id=app_id, app_secret=app_secret, contract_no=contract_no)
        return {
            'contract_no': data.get('contract_no') or contract_no,
            'status': data.get('status') or '',
            'sign_url': data.get('sign_url') or '',
            'signed_at': data.get('signed_at') or '',
            'debug': False,
        }

    def _revoke_contract(self, payload, config):
        contract_no = (payload.get('contract_no') or '').strip()
        if not contract_no:
            raise ServicePluginError('撤销参数不完整（contract_no）')
        if debug_fallback_enabled():
            return {'contract_no': contract_no, 'status': 'revoked', 'debug': True}
        app_id, app_secret = self._credentials(config)
        data = ehqsign.revoke_contract(app_id=app_id, app_secret=app_secret, contract_no=contract_no)
        return {
            'contract_no': data.get('contract_no') or contract_no,
            'status': data.get('status') or 'revoked',
            'debug': False,
        }

    # ------------------------------------------------------------------
    # 回调
    # ------------------------------------------------------------------

    def callback(self, tenant_plugin, request):
        payload = self._callback_payload(tenant_plugin, request)
        event_type = payload.get('event_type') or ''
        status_map = {
            'SIGN_COMPLETED': 'signed',
            'SIGN_REVOKED': 'revoked',
            'SIGN_FAILED': 'failed',
        }
        new_status = status_map.get(event_type)
        if new_status is None:
            return {'handle': 'ignored', 'event_type': event_type}
        contract_no = (payload.get('contract_no') or '').strip()
        if not contract_no:
            raise ServicePluginError('回调缺少 contract_no')
        from orders.models import OrderContract

        contract = OrderContract.objects.filter(contract_no=contract_no).first()
        if contract is None:
            raise ServicePluginError(f'合同不存在：{contract_no}')
        updated = False
        if contract.status != new_status:
            contract.status = new_status
            if new_status == 'signed':
                from django.utils import timezone

                contract.signed_at = timezone.now()
            contract.save(update_fields=['status', 'signed_at', 'updated_at'])
            updated = True
        return {
            'handle': 'contract', 'event_type': event_type,
            'contract_no': contract_no, 'status': new_status, 'updated': updated,
        }

    def _callback_payload(self, tenant_plugin, request):
        try:
            data = json.loads(request.body.decode('utf-8') or '{}')
        except ValueError as exc:
            raise ServicePluginError('回调载荷解析失败') from exc
        if debug_fallback_enabled():
            if data.get('dev') is not True:
                raise ServicePluginError('调试模式仅接受 dev 回调载荷（大鸿签验签回调需生产环境）')
            return data
        config = tenant_config(tenant_plugin)
        app_secret = (config.get('app_secret') or '').strip()
        if not app_secret:
            raise ServicePluginError('未配置大鸿签凭证（app_secret）')
        if not ehqsign.verify_sign(data, app_secret):
            raise ServicePluginError('大鸿签回调验签失败')
        return data
