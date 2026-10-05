"""平台控制台 API（控制平面，挂载于 /console/api/）。

- /console/ 请求的默认连接已被 TenantRoutingMiddleware 切到控制库，
  auth.User / authtoken.Token / roles 六表均解析到平台平面；
- 所有视图仅认 Token 认证（@authentication_classes([TokenAuthentication])），
  会话与 X-Session-Key 不参与，杜绝租户会话跨平面认证；
- 权限键沿用 D14 三段式（platform:*），平台菜单与角色种子见 console.0001。
"""
import re
from datetime import date, timedelta

from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from roles import services as rbac
from roles.models import UserRole, UserType
from roles.permissions import require_permission
from tenants import services as tenant_services
from tenants.models import DomainBinding, ModuleRegistry, Subscription, Tenant, TenantModule

TENANT_CODE_RE = re.compile(r'^[a-z][a-z0-9_]{1,48}$')
VALID_TENANT_STATUS = {choice.value for choice in Tenant.Status}


def _fmt_dt(value):
    return timezone.localtime(value).strftime('%Y-%m-%d %H:%M:%S') if value else ''


def _fmt_date(value):
    return value.isoformat() if value else ''


def _tenant_brief(tenant):
    return {
        'code': tenant.code,
        'name': tenant.name,
        'status': tenant.status,
        'status_label': tenant.get_status_display(),
        'db_name': tenant.db_name,
        'domains': [d.domain for d in tenant.domains.all()],
        'wx_appid': tenant.wx_appid,
        'has_wx_secret': bool(tenant.wx_secret_encrypted),
        'created_at': _fmt_dt(tenant.created_at),
    }


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@permission_classes([AllowAny])
def login(request):
    username = str(request.data.get('username', '')).strip()
    password = request.data.get('password', '')
    if not username or not password:
        return Response({'detail': '用户名和密码不能为空'}, status=status.HTTP_400_BAD_REQUEST)
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response({'detail': '用户名或密码错误'}, status=status.HTTP_401_UNAUTHORIZED)
    is_platform = user.is_superuser or UserRole.objects.filter(
        user=user, role__user_type=UserType.PLATFORM, role__status=True,
    ).exists()
    if not is_platform:
        return Response({'detail': '该账号无平台权限'}, status=status.HTTP_403_FORBIDDEN)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({
        'token': token.key,
        'user': {'id': user.pk, 'username': user.username, 'is_superuser': user.is_superuser},
        'permission_keys': sorted(rbac.user_permission_keys(user)),
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
def logout(request):
    if request.auth is not None:
        request.auth.delete()
    return Response({'detail': '已退出控制台'})


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
def current_user(request):
    user = request.user
    return Response({
        'id': user.pk,
        'username': user.username,
        'is_superuser': user.is_superuser,
        'permission_keys': sorted(rbac.user_permission_keys(user)),
        'data_scope': rbac.user_data_scope(user),
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
def menus_mine(request):
    return Response({
        'results': rbac.user_menu_tree(request.user, None),
        'permission_keys': sorted(rbac.user_permission_keys(request.user)),
        'data_scope': rbac.user_data_scope(request.user),
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:dashboard:view')
def dashboard_stats(request):
    counts = {
        row['status']: row['n']
        for row in Tenant.objects.values('status').annotate(n=Count('id'))
    }
    active_subs = Subscription.objects.filter(status=Subscription.Status.ACTIVE)
    return Response({
        'tenants': {
            'total': Tenant.objects.count(),
            'active': counts.get(Tenant.Status.ACTIVE, 0),
            'provisioning': counts.get(Tenant.Status.PROVISIONING, 0),
            'suspended': counts.get(Tenant.Status.SUSPENDED, 0),
            'archived': counts.get(Tenant.Status.ARCHIVED, 0),
        },
        'domains': DomainBinding.objects.count(),
        'modules': ModuleRegistry.objects.count(),
        'subscriptions': {
            'total': Subscription.objects.count(),
            'active': active_subs.count(),
            'amount_sum': float(active_subs.aggregate(total=Sum('amount'))['total'] or 0),
        },
        'recent_tenants': [
            _tenant_brief(tenant)
            for tenant in Tenant.objects.prefetch_related('domains').order_by('-created_at')[:5]
        ],
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:tenant:view')
def tenant_list(request):
    queryset = Tenant.objects.prefetch_related('domains', 'tenant_modules').order_by('id')
    status_filter = request.query_params.get('status', '').strip()
    if status_filter:
        queryset = queryset.filter(status=status_filter)
    keyword = request.query_params.get('q', '').strip()
    if keyword:
        queryset = queryset.filter(Q(code__icontains=keyword) | Q(name__icontains=keyword))
    results = []
    for tenant in queryset:
        item = _tenant_brief(tenant)
        item['module_overrides'] = len(tenant.tenant_modules.all())
        results.append(item)
    return Response({'results': results, 'count': len(results)})


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:tenant:create')
def tenant_create(request):
    code = str(request.data.get('code', '')).strip().lower()
    name = str(request.data.get('name', '')).strip() or code
    domain = str(request.data.get('domain', '')).strip().lower() or None
    admin_username = str(request.data.get('admin_username', '')).strip() or None
    admin_password = request.data.get('admin_password') or None
    if not TENANT_CODE_RE.match(code):
        return Response({'detail': '租户编码需为小写字母开头、仅含字母/数字/下划线的 2-49 位标识'}, status=400)
    try:
        tenant, notes = tenant_services.provision_tenant(
            code, name=name, domain=domain,
            admin_username=admin_username, admin_password=admin_password,
        )
    except ValueError as exc:
        return Response({'detail': str(exc)}, status=400)
    return Response({'tenant': _tenant_brief(tenant), 'notes': notes}, status=201)


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:tenant:update')
def tenant_set_status(request, code):
    target = str(request.data.get('status', '')).strip()
    if target not in VALID_TENANT_STATUS:
        return Response({'detail': f'状态需为 {"/".join(sorted(VALID_TENANT_STATUS))}'}, status=400)
    tenant = Tenant.objects.filter(code=code).first()
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    tenant_services.set_tenant_status(tenant, target)
    return Response(_tenant_brief(tenant))


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:tenant:update')
def tenant_set_wechat(request, code):
    """配置租户微信小程序凭证：wx_appid 直接覆盖；wx_secret 为空表示保持不变，clear_secret=true 清空。"""
    tenant = Tenant.objects.filter(code=code).first()
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    if 'wx_appid' in request.data:
        tenant.wx_appid = str(request.data.get('wx_appid') or '').strip()
    if str(request.data.get('clear_secret', '')).lower() in ('1', 'true', 'yes'):
        tenant.wx_secret = ''
    else:
        secret = str(request.data.get('wx_secret') or '')
        if secret:
            tenant.wx_secret = secret
    tenant.save(update_fields=['wx_appid', 'wx_secret_encrypted', 'updated_at'])
    tenant_services.invalidate_tenant_cache(tenant)
    return Response(_tenant_brief(tenant))


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:module:view')
def module_list(request):
    queryset = ModuleRegistry.objects.annotate(override_count=Count('tenant_modules')).order_by('sort', 'id')
    return Response({'results': [
        {
            'id': module.id,
            'code': module.code,
            'name': module.name,
            'description': module.description,
            'is_default_enabled': module.is_default_enabled,
            'sort': module.sort,
            'override_count': module.override_count,
        }
        for module in queryset
    ]})


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:module:view')
def tenant_modules_list(request, code):
    tenant = Tenant.objects.filter(code=code).first()
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    overrides = dict(
        TenantModule.objects.filter(tenant=tenant).values_list('module__code', 'enabled')
    )
    results = []
    for module in ModuleRegistry.objects.order_by('sort', 'id'):
        if module.code in overrides:
            enabled, source = overrides[module.code], 'override'
        else:
            enabled, source = module.is_default_enabled, 'default'
        results.append({
            'code': module.code, 'name': module.name,
            'enabled': enabled, 'source': source,
        })
    return Response({
        'tenant': {'code': tenant.code, 'name': tenant.name},
        'results': results,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:module:update')
def tenant_module_toggle(request, code):
    tenant = Tenant.objects.filter(code=code).first()
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    module_code = str(request.data.get('module', '')).strip()
    if 'enabled' not in request.data:
        return Response({'detail': '缺少 enabled 参数'}, status=400)
    module = ModuleRegistry.objects.filter(code=module_code).first()
    if module is None:
        return Response({'detail': '模块不存在'}, status=404)
    tenant_module, _ = TenantModule.objects.update_or_create(
        tenant=tenant, module=module,
        defaults={'enabled': bool(request.data.get('enabled'))},
    )
    return Response({
        'tenant': tenant.code, 'module': module.code,
        'enabled': tenant_module.enabled,
    })


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:domain:view')
def domain_list(request):
    queryset = DomainBinding.objects.select_related('tenant').order_by('id')
    return Response({'results': [
        {
            'id': binding.id,
            'domain': binding.domain,
            'tenant_code': binding.tenant.code,
            'tenant_name': binding.tenant.name,
            'is_primary': binding.is_primary,
            'verified': binding.verified,
            'created_at': _fmt_dt(binding.created_at),
        }
        for binding in queryset
    ]})


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:domain:create')
def domain_create(request):
    domain = str(request.data.get('domain', '')).strip().lower().rstrip('.')
    tenant_code = str(request.data.get('tenant_code', '')).strip()
    if not domain:
        return Response({'detail': '域名不能为空'}, status=400)
    tenant = Tenant.objects.filter(code=tenant_code).first()
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    if DomainBinding.objects.filter(domain=domain).exists():
        return Response({'detail': '该域名已被绑定'}, status=400)
    binding = DomainBinding.objects.create(
        tenant=tenant, domain=domain,
        is_primary=bool(request.data.get('is_primary', False)),
    )
    tenant_services.invalidate_tenant_cache(tenant)
    return Response({
        'id': binding.id, 'domain': binding.domain, 'tenant_code': tenant.code,
    }, status=201)


@api_view(['DELETE'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:domain:delete')
def domain_delete(request, pk):
    binding = DomainBinding.objects.select_related('tenant').filter(pk=pk).first()
    if binding is None:
        return Response({'detail': '域名绑定不存在'}, status=404)
    tenant, domain = binding.tenant, binding.domain
    binding.delete()
    tenant_services.invalidate_tenant_cache(tenant)
    return Response({'detail': f'已解绑 {domain}', 'tenant': tenant.code})


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


@api_view(['GET'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:subscription:view')
def subscription_list(request):
    queryset = Subscription.objects.select_related('tenant').order_by('-id')
    return Response({'results': [
        {
            'id': item.id,
            'tenant_code': item.tenant.code,
            'tenant_name': item.tenant.name,
            'domain': item.domain,
            'start_date': _fmt_date(item.start_date),
            'end_date': _fmt_date(item.end_date),
            'amount': str(item.amount),
            'status': item.status,
            'status_label': item.get_status_display(),
        }
        for item in queryset
    ]})


@api_view(['POST'])
@authentication_classes([TokenAuthentication])
@require_permission('platform:subscription:create')
def subscription_create(request):
    tenant_code = str(request.data.get('tenant_code', '')).strip()
    domain = str(request.data.get('domain', '')).strip().lower()
    tenant = Tenant.objects.filter(code=tenant_code).first()
    if tenant is None:
        return Response({'detail': '租户不存在'}, status=404)
    if not domain:
        return Response({'detail': '计费域名不能为空'}, status=400)
    start_date = _parse_date(request.data.get('start_date')) or timezone.localdate()
    end_date = _parse_date(request.data.get('end_date')) or (start_date + timedelta(days=365))
    if end_date <= start_date:
        return Response({'detail': '结束日期必须晚于开始日期'}, status=400)
    try:
        subscription = Subscription.objects.create(
            tenant=tenant, domain=domain,
            start_date=start_date, end_date=end_date,
            amount=request.data.get('amount', 0),
        )
    except (ValidationError, ValueError) as exc:
        return Response({'detail': f'参数错误：{exc}'}, status=400)
    return Response({
        'id': subscription.id,
        'tenant_code': tenant.code,
        'domain': subscription.domain,
        'start_date': _fmt_date(subscription.start_date),
        'end_date': _fmt_date(subscription.end_date),
        'amount': str(subscription.amount),
    }, status=201)
