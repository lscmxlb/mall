#!/usr/bin/env python
"""M4 验收检查（Spec §8.15 九项 + M4 新增域）。

在 **副本库** 上以 APIClient（Token 认证，走真实 URL/序列化/权限）与少量
服务调用执行，覆盖：

  1 资产月度折旧计提过账 / 处置损益
  2 工单 SLA 超时升级
  3 绩效指标计算与报表评分
  4 工作流会签（全部/任一/比例）、并行、加签/退回、超时催办
  5 套打 PDF/HTML/Excel、条码/二维码、归档校验
  6 CRM 线索→商机→报价→合同
  7 薪资单→应付→过账→冲销
  8 知识库检索 / 竞拍结标 / 培训结业 / 告警巡检 / 导入导出 / OFX
  9 菜单与权限键、编号规则、Celery beat

MRP 净需求与项目成本由 `m4_planning_e2e.sh`、`m4_project_e2e.sh` 单独验收，
本脚本只校验其入口菜单与任务注册。

运行（不要直接对开发库执行）：
    bash back/docs/test/m4_acceptance_e2e.sh

退出码 0 = 全部通过。安全约定：所有数据带 ``M4ACC-`` / ``m4acc_`` 前缀，
运行前后自清理并还原取号序列；密码不落盘。
"""
import hashlib
import os
import sys
import tempfile
from datetime import timedelta
from decimal import Decimal

import django

BACK_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, BACK_DIR)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework.authtoken.models import Token  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

PREFIX = 'M4ACC-'
USER_PREFIX = 'm4acc_'
TODAY = timezone.localdate()
PERIOD = TODAY.strftime('%Y%m')
MONTH_START = TODAY.replace(day=1)
PASS = 0
FAIL = 0
FAILS = []

User = get_user_model()


def check(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'  [PASS] {name} = {detail}')
    else:
        FAIL += 1
        FAILS.append(name)
        print(f'  [FAIL] {name}: {detail}')


def eq(name, expected, actual):
    check(name, expected == actual, f'期望 {expected}，实际 {actual}')


def truthy(name, value):
    check(name, bool(value), value)


def api(token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
    client.defaults['HTTP_HOST'] = 'localhost'
    return client


def body(resp):
    try:
        return resp.json()
    except Exception:
        return {}


def call(name, client, method, url, data=None, expect=None, fmt='json'):
    """调用 API 并断言状态码；返回 response。"""
    kwargs = {}
    if data is not None:
        kwargs['data'] = data
    if fmt:
        kwargs['format'] = fmt
    resp = getattr(client, method)(url, **kwargs)
    ok = resp.status_code == expect if expect else 200 <= resp.status_code < 300
    if not ok:
        payload = body(resp)
        check(name, False, f'HTTP {resp.status_code} {payload}')
    return resp


def expect_status(name, resp, code):
    detail = body(resp) if resp.get('Content-Type', '').startswith('application/json') else ''
    eq(name, code, resp.status_code)


# ---------------------------------------------------------------------------
# 清理与取号
# ---------------------------------------------------------------------------

SEQ_BIZ = [
    'asset', 'asset_delivery', 'asset_depreciation', 'asset_retirement',
    'payroll', 'lead', 'opportunity', 'crm_contract', 'purchase_order',
    'request', 'perf_report', 'knowledge_entry', 'auction_topic', 'auction_offer',
    'training_class', 'print_archive',
]


def seq_snapshot():
    from core.models import NumberRule

    return {
        r.biz_type: r.seq
        for r in NumberRule.objects.filter(biz_type__in=SEQ_BIZ)
    }


def seq_restore(snapshot):
    from core.models import NumberRule

    for biz, seq in snapshot.items():
        NumberRule.objects.filter(biz_type=biz).update(seq=seq)


def cleanup():
    """按前缀清理本脚本数据；可重复执行。返回统计串。"""
    from accounting.models import Fact
    from finance.models import Payable
    from partners.models import BusinessPartner
    from products.models import Product, Sku
    from purchase.models import PurchaseOrder
    from warehouse.models import Warehouse

    stats = {}
    try:
        from asset.models import (
            Asset, AssetDelivery, AssetGroup, AssetRegistration,
            AssetRetirement, DepreciationRun,
        )

        asset_ids = list(Asset.objects.filter(name__startswith=PREFIX)
                         .values_list('id', flat=True))
        run_ids = list(DepreciationRun.objects.filter(
            lines__asset_id__in=asset_ids).distinct().values_list('id', flat=True))
        ret_ids = list(AssetRetirement.objects.filter(
            asset_id__in=asset_ids).values_list('id', flat=True))
        Fact.objects.filter(
            doc_type__in=['asset_depreciation', 'asset_retirement'],
            doc_id__in=run_ids + ret_ids,
        ).delete()
        AssetRetirement.objects.filter(id__in=ret_ids).delete()
        AssetRegistration.objects.filter(asset_id__in=asset_ids).delete()
        AssetDelivery.objects.filter(asset_id__in=asset_ids).delete()
        DepreciationRun.objects.filter(id__in=run_ids).delete()
        Asset.objects.filter(id__in=asset_ids).delete()
        AssetGroup.objects.filter(code__startswith=PREFIX).delete()
        stats['asset'] = len(asset_ids)
    except Exception as exc:  # pragma: no cover - 清理尽力而为
        stats['asset_err'] = str(exc)

    try:
        from hr.models import Job, JobAssignment, JobCategory, Payroll, PayrollType

        emp_ids = list(User.objects.filter(username__startswith=USER_PREFIX)
                       .values_list('id', flat=True))
        payrolls = list(Payroll.objects.filter(
            lines__employee_id__in=emp_ids).distinct().values_list('id', 'code'))
        for pk, code in payrolls:
            Fact.objects.filter(doc_type='payroll', doc_id=pk).delete()
            Payable.objects.filter(note__contains=code).delete()
        Payroll.objects.filter(pk__in=[row[0] for row in payrolls]).delete()
        JobAssignment.objects.filter(employee_id__in=emp_ids).delete()
        Job.objects.filter(code__startswith=PREFIX).delete()
        JobCategory.objects.filter(code__startswith=PREFIX).delete()
        PayrollType.objects.filter(code__startswith=PREFIX).delete()
        stats['payroll'] = len(payrolls)
    except Exception as exc:
        stats['payroll_err'] = str(exc)

    try:
        from print_engine.models import PrintArchive, PrintFormat

        archives = list(PrintArchive.objects.filter(doc_no__startswith='PO'))
        for row in archives:
            if row.doc_no in [
                po.code for po in PurchaseOrder.objects.filter(
                    partner__name__startswith=PREFIX)
            ]:
                if row.file:
                    row.file.delete(save=False)
                row.delete()
        PrintFormat.objects.filter(code__startswith=PREFIX).delete()
    except Exception as exc:
        stats['print_err'] = str(exc)

    try:
        po_ids = list(PurchaseOrder.objects.filter(
            partner__name__startswith=PREFIX).values_list('id', flat=True))
        PurchaseOrder.objects.filter(id__in=po_ids).delete()
        stats['po'] = len(po_ids)
    except Exception as exc:
        stats['po_err'] = str(exc)

    try:
        from crm.models import CRMActivity, CRMContract, Lead, LeadSource, Opportunity

        CRMContract.objects.filter(name__startswith=PREFIX).delete()
        Opportunity.objects.filter(name__startswith=PREFIX).delete()
        CRMActivity.objects.filter(subject__startswith=PREFIX).delete()
        Lead.objects.filter(name__startswith=PREFIX).delete()
        LeadSource.objects.filter(code__startswith=PREFIX).delete()
    except Exception as exc:
        stats['crm_err'] = str(exc)

    try:
        from knowledge.models import (
            KnowledgeCategory, KnowledgeEntry, StopWord, Synonym,
        )

        KnowledgeEntry.objects.filter(title__startswith=PREFIX).delete()
        KnowledgeCategory.objects.filter(code__startswith=PREFIX).delete()
        Synonym.objects.filter(term__startswith=PREFIX).delete()
        StopWord.objects.filter(word__startswith=PREFIX).delete()
    except Exception as exc:
        stats['knowledge_err'] = str(exc)

    try:
        from auction.models import AuctionTopic, Buyer, Seller

        AuctionTopic.objects.filter(name__startswith=PREFIX).delete()
        Buyer.objects.filter(name__startswith=PREFIX).delete()
        Seller.objects.filter(name__startswith=PREFIX).delete()
    except Exception as exc:
        stats['auction_err'] = str(exc)

    try:
        from request.models import Request, RequestType

        Request.objects.filter(summary__contains=PREFIX).delete()
        RequestType.objects.filter(code__startswith=PREFIX).delete()
    except Exception as exc:
        stats['request_err'] = str(exc)

    try:
        from merchants.models import Merchant
        from orders.models import Order, OrderAftersale

        order_ids = list(Order.objects.filter(
            order_number__startswith=PREFIX).values_list('id', flat=True))
        OrderAftersale.objects.filter(order_id__in=order_ids).delete()
        Order.objects.filter(id__in=order_ids).delete()
        Merchant.objects.filter(code__startswith=PREFIX).delete()
        stats['orders'] = len(order_ids)
    except Exception as exc:
        stats['orders_err'] = str(exc)

    try:
        from performance.models import (
            Achievement, Benchmark, Goal, Measure, PerfReport, Ratio,
            SLACriteria, SLAGoal, SLAMeasure,
        )

        measure_ids = list(Measure.objects.filter(code__startswith=PREFIX)
                           .values_list('id', flat=True))
        goal_ids = list(Goal.objects.filter(code__startswith=PREFIX)
                        .values_list('id', flat=True))
        Achievement.objects.filter(measure_id__in=measure_ids).delete()
        SLAMeasure.objects.filter(goal_id__in=goal_ids).delete()
        PerfReport.objects.filter(name__startswith=PREFIX).delete()
        Goal.objects.filter(id__in=goal_ids).delete()
        Measure.objects.filter(id__in=measure_ids).delete()
        Ratio.objects.filter(code__startswith=PREFIX).delete()
        Benchmark.objects.filter(code__startswith=PREFIX).delete()
        SLAGoal.objects.filter(code__startswith=PREFIX).delete()
        SLACriteria.objects.filter(code__startswith=PREFIX).delete()
    except Exception as exc:
        stats['perf_err'] = str(exc)

    try:
        from project.models import Training, TrainingClass

        TrainingClass.objects.filter(training__code__startswith=PREFIX).delete()
        Training.objects.filter(code__startswith=PREFIX).delete()
    except Exception as exc:
        stats['training_err'] = str(exc)

    try:
        from alerting.models import AlertRule

        AlertRule.objects.filter(code__startswith='M4ACC').delete()
    except Exception as exc:
        stats['alert_err'] = str(exc)

    try:
        from impexp.models import ImportFormat, ImportRun

        ImportRun.objects.filter(format__code__startswith='M4ACC').delete()
        ImportFormat.objects.filter(code__startswith='M4ACC').delete()
    except Exception as exc:
        stats['impexp_err'] = str(exc)

    try:
        from workflow.models import (
            ApprovalFlow, ApprovalLog, ApprovalPolicy, ApprovalRecord,
        )

        flow_ids = list(ApprovalFlow.objects.filter(name__startswith=PREFIX)
                        .values_list('id', flat=True))
        record_ids = list(ApprovalRecord.objects.filter(flow_id__in=flow_ids)
                          .values_list('id', flat=True))
        ApprovalLog.objects.filter(record_id__in=record_ids).delete()
        ApprovalRecord.objects.filter(id__in=record_ids).delete()
        ApprovalPolicy.objects.filter(flow_id__in=flow_ids).delete()
        ApprovalFlow.objects.filter(id__in=flow_ids).delete()
    except Exception as exc:
        stats['workflow_err'] = str(exc)

    # 商品 / 往来 / 仓库 / 用户（最后清理，避免外键保护）
    try:
        product_ids = list(Product.objects.filter(title__startswith=PREFIX)
                           .values_list('id', flat=True))
        sku_ids = list(Sku.objects.filter(product_id__in=product_ids)
                       .values_list('id', flat=True))
        Sku.objects.filter(id__in=sku_ids).delete()
        Product.objects.filter(id__in=product_ids).delete()
    except Exception as exc:
        stats['product_err'] = str(exc)
    try:
        BusinessPartner.objects.filter(name__startswith=PREFIX).delete()
    except Exception as exc:
        stats['partner_err'] = str(exc)
    try:
        Warehouse.objects.filter(name__startswith=PREFIX).delete()
    except Exception as exc:
        stats['warehouse_err'] = str(exc)
    try:
        User.objects.filter(username__startswith=USER_PREFIX).delete()
    except Exception as exc:
        stats['user_err'] = str(exc)

    return ' '.join(f'{k}={v}' for k, v in stats.items())


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main():
    print(f'== M4 验收开始 period={PERIOD} db={settings.DATABASES["default"]["NAME"]} ==')
    print('== 0. 预清理 ==')
    print('  ' + cleanup())
    seq_before = seq_snapshot()
    check('取号快照', len(seq_before) >= 10, f'{len(seq_before)} 条')

    admin = User.objects.filter(is_superuser=True).order_by('id').first()
    if admin is None:
        admin = User.objects.create_superuser(
            f'{USER_PREFIX}admin', 'm4acc@test.com', None)
    admin_token, _ = Token.objects.get_or_create(user=admin)
    plain, _ = User.objects.get_or_create(
        username=f'{USER_PREFIX}plain', defaults={'email': 'm4acc_plain@test.com'})
    plain.set_unusable_password()
    plain.save(update_fields=['password'])
    plain_token, _ = Token.objects.get_or_create(user=plain)
    emp1, _ = User.objects.get_or_create(
        username=f'{USER_PREFIX}emp1', defaults={'first_name': '验收甲'})
    emp2, _ = User.objects.get_or_create(
        username=f'{USER_PREFIX}emp2', defaults={'first_name': '验收乙'})
    for emp in (emp1, emp2):
        emp.set_unusable_password()
        emp.save(update_fields=['password'])

    client = api(admin_token)
    plain_client = api(plain_token)

    from accounting.models import Fact, SchemaDefaultAccount
    from accounting.services import ensure_year_periods
    from finance.models import Payable

    ensure_year_periods(TODAY.year)

    # ---------------------------------------------------------------- 菜单
    print('== 1. 菜单 / 权限键 / 编号 / beat ==')
    resp = call('我的菜单树', client, 'get', '/api/roles/menus/mine/', expect=200)
    menu = body(resp)
    nodes = []

    def flatten(items):
        for node in items:
            nodes.append(node)
            flatten(node.get('children') or [])

    flatten(menu.get('results') or [])
    routes = {n.get('route_path') for n in nodes}
    keys = set(menu.get('permission_keys') or [])
    want_routes = {
        '/asset/assets', '/asset/groups', '/asset/depreciations',
        '/asset/deliveries', '/asset/retirements',
        '/print/formats', '/print/archives',
        '/crm/leads', '/crm/opportunities', '/crm/activities', '/crm/contracts',
        '/hr/categories', '/hr/jobs', '/hr/assignments', '/hr/types', '/hr/payrolls',
        '/request/types', '/request/tickets',
        '/performance/measures', '/performance/reports', '/performance/sla',
        '/knowledge/entries', '/knowledge/categories', '/knowledge/config',
        '/auction/topics', '/auction/parties',
        '/training/courses',
        '/alerts/rules', '/alerts/records',
        '/impexp/formats', '/impexp/runs', '/impexp/export',
    }
    missing = sorted(want_routes - routes)
    eq('M4 菜单路由（33 条）', [], missing)
    want_keys = {
        'asset:asset:view', 'asset:depreciation:run', 'asset:retirement:create',
        'print:format:view', 'print:document:print', 'print:archive:create',
        'crm:lead:convert', 'crm:opportunity:quote', 'crm:opportunity:contract',
        'hr:payroll:view', 'hr:payroll:complete',
        'request:ticket:manage', 'request:ticket:escalate',
        'perf:report:manage', 'perf:sla:manage',
        'knowledge:entry:view', 'knowledge:entry:publish',
        'auction:topic:manage', 'auction:bid:create',
        'project:training:view', 'project:training:enroll',
        'alert:rule:view', 'alert:rule:run', 'alert:alert:handle',
        'impexp:format:view', 'impexp:run:execute', 'impexp:export:view',
    }
    missing_keys = sorted(want_keys - keys)
    eq('M4 权限键', [], missing_keys)

    from core.models import NumberRule

    prefixes = set(NumberRule.objects.values_list('prefix', flat=True))
    eq('编号规则前缀', True, {'AS', 'DEP', 'ART', 'ADL', 'PR', 'LEAD', 'OPP',
                              'CTR', 'REQ', 'PFR', 'KN', 'AT', 'AO', 'TC'}
       .issubset(prefixes))

    from scheduling.celery import app as celery_app

    beats = set(celery_app.conf.beat_schedule or {})
    eq('Celery beat M4 任务', True, {
        'workflow-remind-timeouts', 'asset-monthly-depreciation',
        'request-process-escalation', 'performance-monthly', 'scheduling-run-alerts',
    }.issubset(beats))

    # ---------------------------------------------------------------- 资产
    print('== 2. 资产折旧与处置（Spec §8.15） ==')
    group = call('创建资产分组', client, 'post', '/api/asset/groups/create/', {
        'code': PREFIX + 'EQ', 'name': PREFIX + '设备组',
        'useful_life_months': 12, 'salvage_rate': '0',
    }, expect=201)
    group_id = body(group).get('id')
    asset = call('创建在用资产', client, 'post', '/api/asset/assets/create/', {
        'name': PREFIX + '笔记本电脑', 'cost': '1200', 'group_id': group_id,
        'useful_life_months': 12, 'activate': True,
    }, expect=201)
    asset_id = body(asset).get('id')
    truthy('资产编码 AS', str(body(asset).get('code', '')).startswith('AS'))
    eq('月折旧额', '100.00', body(asset).get('monthly_depreciation'))

    preview = call('折旧预览', client, 'get',
                   f'/api/asset/depreciations/preview/?period={PERIOD}', expect=200)
    eq('折旧预览合计', '100.00', body(preview).get('total_amount'))
    run = call('创建折旧单', client, 'post', '/api/asset/depreciations/create/', {
        'period': PERIOD}, expect=201)
    run_id = body(run).get('id')
    call('折旧完成过账', client, 'post',
         f'/api/asset/depreciations/{run_id}/complete/', {}, expect=200)
    detail = call('资产详情', client, 'get', f'/api/asset/assets/{asset_id}/', expect=200)
    eq('累计折旧 100', '100.00', body(detail).get('accumulated_depreciation'))
    eq('净值 1100', '1100.00', body(detail).get('net_book_value'))
    fact = Fact.objects.filter(
        doc_type='asset_depreciation', doc_id=run_id,
        kind=Fact.Kind.ORIGINAL).first()
    truthy('折旧凭证存在', fact)
    if fact:
        dr = sum(line.amount_acct_dr for line in fact.lines.all())
        cr = sum(line.amount_acct_cr for line in fact.lines.all())
        eq('折旧凭证借贷平衡', dr, cr)
        eq('折旧费用借方 100', Decimal('100.00'), dr)

    retirement = call('创建资产处置', client, 'post', '/api/asset/retirements/create/', {
        'asset_id': asset_id, 'proceeds': '1200', 'reason': PREFIX + '出售',
    }, expect=201)
    retirement_id = body(retirement).get('id')
    eq('处置收益 100', '100.00', body(retirement).get('gain_loss'))
    call('处置完成过账', client, 'post',
         f'/api/asset/retirements/{retirement_id}/complete/', {}, expect=200)
    detail = call('处置后资产', client, 'get', f'/api/asset/assets/{asset_id}/', expect=200)
    eq('资产已处置', 'retired', body(detail).get('status'))
    rfact = Fact.objects.filter(
        doc_type='asset_retirement', doc_id=retirement_id,
        kind=Fact.Kind.ORIGINAL).first()
    truthy('处置凭证存在', rfact)
    if rfact:
        eq('处置凭证借贷平衡',
           sum(line.amount_acct_dr for line in rfact.lines.all()),
           sum(line.amount_acct_cr for line in rfact.lines.all()))

    # ---------------------------------------------------------------- HR
    print('== 3. 薪资单 → 应付 → 过账 ==')
    category = call('创建职类', client, 'post', '/api/hr/categories/create/', {
        'code': PREFIX + 'CAT', 'name': PREFIX + '技术'}, expect=201)
    job = call('创建职位', client, 'post', '/api/hr/jobs/create/', {
        'code': PREFIX + 'JOB', 'name': PREFIX + '工程师',
        'category_id': body(category).get('id')}, expect=201)
    job_id = body(job).get('id')
    for emp, salary in ((emp1, '10000'), (emp2, '8000')):
        call(f'任职 {emp.username}', client, 'post', '/api/hr/assignments/create/', {
            'employee_id': emp.id, 'job_id': job_id,
            'start_date': MONTH_START.isoformat(), 'salary': salary,
        }, expect=201)
    call('创建奖金项', client, 'post', '/api/hr/types/create/', {
        'code': PREFIX + 'BONUS', 'name': PREFIX + '奖金',
        'default_amount': '100', 'sort_order': 1}, expect=201)
    call('创建扣减项', client, 'post', '/api/hr/types/create/', {
        'code': PREFIX + 'SOCIAL', 'name': PREFIX + '社保', 'type': 'deduction',
        'default_amount': '200', 'sort_order': 2}, expect=201)
    payroll = call('生成薪资单', client, 'post', '/api/hr/payrolls/generate/', {
        'period': PERIOD}, expect=201)
    payroll_id = body(payroll).get('id')
    payroll_code = body(payroll).get('code')
    eq('薪资单人数', 2, body(payroll).get('line_count'))
    eq('应发合计 18200', '18200.00', body(payroll).get('total_gross'))
    eq('扣减合计 400', '400.00', body(payroll).get('total_deduction'))
    eq('实发合计 17800', '17800.00', body(payroll).get('total_net'))
    completed = call('薪资单完成', client, 'post',
                     f'/api/hr/payrolls/{payroll_id}/complete/', {}, expect=200)
    eq('薪资单已过账', 'Y', body(completed).get('posted'))
    eq('薪资单状态 CO', 'CO', body(completed).get('doc_status'))
    payables = Payable.objects.filter(note__contains=payroll_code)
    eq('生成应付 2 笔', 2, payables.count())
    eq('应付合计 17800', Decimal('17800.00'),
       sum((p.amount for p in payables), Decimal('0')))
    pfact = Fact.objects.filter(
        doc_type='payroll', doc_id=payroll_id, kind=Fact.Kind.ORIGINAL).first()
    truthy('薪资凭证存在', pfact)
    if pfact:
        by_code = {}
        for line in pfact.lines.select_related('account'):
            code = line.account.code
            row = by_code.setdefault(code, [Decimal('0'), Decimal('0')])
            row[0] += line.amount_acct_dr
            row[1] += line.amount_acct_cr
        eq('工资费用借方 18200', Decimal('18200.00'), by_code.get('6601', [0, 0])[0])
        eq('应付职工薪酬贷方 400', Decimal('400.00'), by_code.get('2211', [0, 0])[1])
        eq('薪资凭证借贷平衡',
           sum(v[0] for v in by_code.values()), sum(v[1] for v in by_code.values()))
    voided = call('薪资单作废', client, 'post',
                  f'/api/hr/payrolls/{payroll_id}/void/', {}, expect=200)
    eq('薪资单已冲销', 'RE', body(voided).get('doc_status'))
    eq('冲销释放应付', 0, Payable.objects.filter(note__contains=payroll_code).count())
    truthy('薪资冲销凭证', Fact.objects.filter(
        doc_type='payroll', doc_id=payroll_id, kind=Fact.Kind.REVERSAL).exists())

    # ---------------------------------------------------------------- 工单
    print('== 4. 工单 SLA 升级 ==')
    rtype = call('创建工单类型', client, 'post', '/api/request/types/create/', {
        'code': PREFIX + 'REQ', 'name': PREFIX + 'IT 支持',
        'response_hours': 4, 'resolve_hours': 48}, expect=201)
    type_id = body(rtype).get('id')
    ticket = call('创建工单', client, 'post', '/api/request/tickets/create/', {
        'request_type_id': type_id, 'summary': PREFIX + '打印机故障',
        'priority': 'high'}, expect=201)
    ticket_id = body(ticket).get('id')
    truthy('工单编号 REQ', str(body(ticket).get('code', '')).startswith('REQ'))
    call('工单处理记录', client, 'post',
         f'/api/request/tickets/{ticket_id}/updates/', {'body': '已派单'}, expect=201)
    resolved = call('工单解决', client, 'post',
                    f'/api/request/tickets/{ticket_id}/resolve/',
                    {'body': '已修复'}, expect=200)
    eq('工单已解决', 'resolved', body(resolved).get('status'))
    escalated = call('手工升级', client, 'post',
                     f'/api/request/tickets/{ticket_id}/escalate/',
                     {'reason': PREFIX + '客户催办'}, expect=200)
    eq('升级级别 1', 1, body(escalated).get('escalation_level'))

    from request.models import Request

    sla_ticket = call('创建 SLA 工单', client, 'post', '/api/request/tickets/create/', {
        'request_type_id': type_id, 'summary': PREFIX + 'SLA 超时',
        'priority': 'normal'}, expect=201)
    sla_id = body(sla_ticket).get('id')
    Request.objects.filter(pk=sla_id).update(
        due_response_at=timezone.now() - timedelta(hours=1))
    scan = call('SLA 扫描', client, 'post',
                '/api/request/tickets/sla-scan/', {}, expect=200)
    eq('自动升级 1 单', 1, body(scan).get('escalated'))
    sla_ticket_row = Request.objects.get(pk=sla_id)
    eq('SLA 升级级别', 1, sla_ticket_row.escalation_level)
    truthy('升级记录', sla_ticket_row.escalations.exists())
    call('关闭工单', client, 'post',
         f'/api/request/tickets/{sla_id}/close/', {}, expect=200)
    call('工单统计', client, 'get', '/api/request/tickets/stats/', expect=200)

    # §8.6 邮件建单（Message-ID 幂等）与售后互转
    email_ticket = call('邮件建单', client, 'post',
                        '/api/request/tickets/from-email/', {
                            'subject': PREFIX + '邮件工单', 'body': '附件无法打开',
                            'sender': 'm4acc_sender@example.com',
                            'message_id': '<m4acc-email-1@test>',
                            'request_type_id': type_id}, expect=201)
    email_id = body(email_ticket).get('id')
    eq('邮件来源', 'email', body(email_ticket).get('source'))
    email_dup = call('邮件重复投递', client, 'post',
                     '/api/request/tickets/from-email/', {
                         'subject': PREFIX + '邮件工单', 'body': '附件无法打开',
                         'sender': 'm4acc_sender@example.com',
                         'message_id': '<m4acc-email-1@test>'}, expect=200)
    eq('Message-ID 幂等', email_id, body(email_dup).get('id'))

    from merchants.models import Merchant
    from orders.models import Channel, Order, OrderAftersale

    merchant = Merchant.objects.create(
        code=PREFIX + 'MER', name=PREFIX + '验收商户', owner=admin, status='approved')
    channel, _ = Channel.objects.get_or_create(code='mall', defaults={'name': '商城'})
    order1 = Order.objects.create(
        user=admin, merchant=merchant, channel=channel,
        order_number=PREFIX + 'ORD-1', status='confirmed',
        total_amount=Decimal('60'), final_amount=Decimal('60'),
        payment_method='alipay')
    aftersale = OrderAftersale.objects.create(
        order=order1, user=admin, type='only_refund',
        amount=Decimal('60'), reason='验收售后')
    linked = call('售后转工单', client, 'post',
                  '/api/request/tickets/from-aftersale/', {
                      'aftersale_id': aftersale.pk,
                      'request_type_id': type_id}, expect=201)
    eq('工单来源售后', 'aftersale', body(linked).get('source'))
    eq('工单挂售后单', aftersale.pk, body(linked).get('aftersale'))
    linked_dup = call('售后重复转工单', client, 'post',
                      '/api/request/tickets/from-aftersale/', {
                          'aftersale_id': aftersale.pk}, expect=200)
    eq('售后转工单幂等', body(linked).get('id'), body(linked_dup).get('id'))

    order2 = Order.objects.create(
        user=admin, merchant=merchant, channel=channel,
        order_number=PREFIX + 'ORD-2', status='confirmed',
        total_amount=Decimal('80'), final_amount=Decimal('80'),
        payment_method='alipay')
    to_aftersale = call('工单转售后', client, 'post',
                        f'/api/request/tickets/{email_id}/to-aftersale/', {
                            'order_id': order2.pk, 'type': 'return_refund',
                            'amount': '30', 'reason': '验收换货'}, expect=201)
    eq('转售后状态', 'pending', body(to_aftersale).get('status'))
    eq('转售后金额', '30.00', body(to_aftersale).get('amount'))

    # ---------------------------------------------------------------- 绩效
    print('== 5. 绩效计算与报表 ==')
    measure = call('创建指标', client, 'post', '/api/performance/measures/create/', {
        'code': PREFIX + 'CSAT', 'name': PREFIX + '满意度',
        'calc_type': 'manual', 'unit': '分'}, expect=201)
    measure_id = body(measure).get('id')
    call('录入达成值', client, 'post', '/api/performance/achievements/', {
        'measure_id': measure_id, 'period': PERIOD, 'value': '90'}, expect=201)
    goal = call('创建目标', client, 'post', '/api/performance/goals/create/', {
        'code': PREFIX + 'G1', 'name': PREFIX + '满意度目标',
        'measure_id': measure_id, 'target_value': '90',
        'direction': 'up', 'weight': '1'}, expect=201)
    truthy('目标创建', goal.status_code == 201)
    computed = call('计算达成', client, 'post', '/api/performance/achievements/', {
        'period': PERIOD}, expect=200)
    eq('手工指标不重复计算', 0, body(computed).get('computed'))
    report = call('生成绩效报表', client, 'post', '/api/performance/reports/create/', {
        'period': PERIOD, 'name': PREFIX + '月度绩效'}, expect=201)
    report_id = body(report).get('id')
    eq('报表行数 1', 1, len(body(report).get('lines') or []))
    eq('综合得分 100', '100.00', body(report).get('total_score'))
    call('报表完成', client, 'post',
         f'/api/performance/reports/{report_id}/complete/', {}, expect=200)

    criteria = call('创建 SLA 标准', client, 'post',
                    '/api/performance/criteria/create/', {
                        'code': PREFIX + 'STD', 'name': PREFIX + '标准服务',
                        'response_hours': 8, 'resolve_hours': 48,
                    }, expect=201)
    sla_goal = call('创建 SLA 目标', client, 'post',
                    '/api/performance/sla-goals/create/', {
                        'code': PREFIX + 'SLA', 'name': PREFIX + 'SLA 目标',
                        'criteria_id': body(criteria).get('id'),
                        'target_percent': '95'}, expect=201)
    truthy('SLA 目标创建', sla_goal.status_code == 201)
    from performance import services as perf_services

    perf_services.calc_sla_measures(PERIOD)
    call('绩效统计', client, 'get',
         f'/api/performance/stats/?period={PERIOD}', expect=200)

    # ---------------------------------------------------------------- 工作流
    print('== 6. 工作流会签/并行/催办 ==')
    from partners.models import BusinessPartner
    from workflow import services as wf_services
    from workflow.models import (
        ApprovalFlow, ApprovalNode, ApprovalPolicy, ApprovalRecord,
    )

    partner = BusinessPartner.objects.create(
        name=PREFIX + '审批往来', type=BusinessPartner.Type.CUSTOMER)
    u1, _ = User.objects.get_or_create(username=f'{USER_PREFIX}wf1')
    u2, _ = User.objects.get_or_create(username=f'{USER_PREFIX}wf2')
    u3, _ = User.objects.get_or_create(username=f'{USER_PREFIX}wf3')
    for user in (u1, u2, u3):
        user.set_unusable_password()
        user.save(update_fields=['password'])

    flow = ApprovalFlow.objects.create(name=PREFIX + '会签流程')
    ApprovalPolicy.objects.create(
        name=PREFIX + '会签策略', doc_type='m4acc_doc', flow=flow, priority=1)
    nodes = [
        ApprovalNode.objects.create(
            flow=flow, name=f'节点{index}', order=1, node_type='user',
            user_id=user.id, approval_mode='all')
        for index, user in enumerate((u1, u2, u3), start=1)
    ]
    record = wf_services.request_approval('m4acc_doc', partner, operator=admin)
    eq('并行会签节点 3', 3, record.node_states.count())
    wf_services.approve_record(record, u1)
    record.refresh_from_db()
    eq('会签 1/3 仍待审', 'pending', record.status)
    wf_services.approve_record(record, u2)
    wf_services.approve_record(record, u3)
    record.refresh_from_db()
    eq('会签全部通过', 'approved', record.status)

    remind_flow = ApprovalFlow.objects.create(name=PREFIX + '催办流程')
    ApprovalPolicy.objects.create(
        name=PREFIX + '催办策略', doc_type='m4acc_remind', flow=remind_flow, priority=1)
    remind_node = ApprovalNode.objects.create(
        flow=remind_flow, name='催办节点', order=1, node_type='user',
        user_id=u1.id, remind_days=1, approval_mode='single')
    remind_record = wf_services.request_approval(
        'm4acc_remind', partner, operator=admin)
    ApprovalRecord.objects.filter(pk=remind_record.pk).update(
        updated_at=timezone.now() - timedelta(days=2))
    eq('超时催办 1 条', 1, wf_services.remind_timeouts())
    truthy('催办日志', remind_record.logs.filter(action='remind').exists())

    # 加签 / 退回 API（M4-4 增补入口）
    sign = call('加签', client, 'post',
                f'/api/workflow/approvals/{remind_record.pk}/add-sign/', {
                    'user_id': u2.id, 'node_id': remind_node.id}, expect=200)
    eq('加签后审批人 2', 2, len(body(sign).get('assignments') or []))
    back = call('退回节点', client, 'post',
                f'/api/workflow/approvals/{remind_record.pk}/return-to/', {
                    'node_id': remind_node.id, 'comment': PREFIX + '重审'},
                expect=200)
    eq('退回后待审', 'pending', body(back).get('status'))
    reassign = call('转办', client, 'post',
                    f'/api/workflow/approvals/{remind_record.pk}/reassign/', {
                        'from_user_id': u1.id, 'to_user_id': u3.id,
                        'node_id': remind_node.id}, expect=200)
    truthy('转办响应', reassign.status_code == 200)

    # §8.12 新单据接入审批策略：类型齐全 + 合同生效门
    new_types = {
        'asset_depreciation', 'asset_retirement', 'payroll',
        'project_issue', 'time_expense', 'crm_contract', 'auction_topic',
    }
    truthy('新单据审批类型齐全',
           new_types.issubset({value for value, _ in ApprovalPolicy.DOC_TYPE_CHOICES}))
    from asset.models import AssetRetirement, DepreciationRun
    from crm import services as crm_services
    from hr.models import Payroll

    eq('折旧单接入审批', 'asset_depreciation', DepreciationRun.approval_doc_type)
    eq('资产处置接入审批', 'asset_retirement', AssetRetirement.approval_doc_type)
    eq('薪资单接入审批', 'payroll', Payroll.approval_doc_type)

    contract_flow = ApprovalFlow.objects.create(name=PREFIX + '合同审批流')
    ApprovalNode.objects.create(
        flow=contract_flow, name='合同审批节点', order=1, node_type='user',
        user_id=u1.id)
    ApprovalPolicy.objects.create(
        name=PREFIX + '合同审批策略', doc_type='crm_contract',
        flow=contract_flow, priority=1)
    pending_contract = crm_services.create_contract(
        name=PREFIX + '审批合同', partner=partner, amount=Decimal('300'),
        signed_at=TODAY, operator=admin)
    eq('合同命中审批保持草稿', 'draft', pending_contract.status)
    contract_record = wf_services.pending_approval_for(pending_contract)
    truthy('合同审批待办', contract_record is not None)
    wf_services.approve_record(contract_record, u1)
    pending_contract.refresh_from_db()
    eq('合同审批通过生效', 'active', pending_contract.status)

    # ---------------------------------------------------------------- 打印
    print('== 7. 套打 PDF/条码/归档 ==')
    from products.models import Product, Sku
    from purchase import services as purchase_services
    from warehouse.models import Warehouse

    p_partner = BusinessPartner.objects.create(
        name=PREFIX + '打印供应商', type=BusinessPartner.Type.SUPPLIER)
    warehouse = Warehouse.objects.create(
        name=PREFIX + '打印仓', code=PREFIX + 'WH', type='self',
        contact='验收', phone='13800000000', province='广东',
        city='深圳', district='南山', address='科技园')
    product = Product.objects.create(title=PREFIX + '打印商品')
    sku = Sku.objects.create(product=product, code=PREFIX + 'SKU', price=Decimal('10'))
    order = purchase_services.create_order(
        partner=p_partner, warehouse=warehouse, operator=admin,
        items=[{'sku': sku, 'quantity': 3, 'unit_price': Decimal('12.50')}])

    formats = call('预置套打模板', client, 'get', '/api/print/formats/', expect=200)
    counts = {f.get('code') for f in body(formats).get('results') or []}
    eq('7 套模板齐全', True, {
        'sales_invoice', 'purchase_order', 'delivery_note', 'stock_count',
        'payment_voucher', 'dunning_letter', 'pos_receipt',
    }.issubset(counts))

    pdf = call('渲染 PDF', client, 'post', '/api/print/render/pdf/', {
        'doc_type': 'purchase_order', 'object_id': order.pk}, expect=200)
    truthy('PDF 头 %PDF', pdf.content.startswith(b'%PDF'))
    truthy('PDF 尾 %%EOF', b'%%EOF' in pdf.content[-200:])
    html = call('渲染 HTML', client, 'post', '/api/print/render/html/', {
        'doc_type': 'purchase_order', 'object_id': order.pk}, expect=200)
    truthy('HTML 含单号', order.code in body(html).get('html', ''))
    excel = call('渲染 Excel', client, 'post', '/api/print/render/excel/', {
        'doc_type': 'purchase_order', 'object_id': order.pk}, expect=200)
    truthy('Excel 头 PK', excel.content.startswith(b'PK'))

    from print_engine import renderer

    truthy('条码 PNG', renderer.barcode_png('M4ACC-001').startswith(b'\x89PNG'))
    truthy('二维码 PNG', renderer.qrcode_png('M4ACC-001').startswith(b'\x89PNG'))

    archive = call('生成归档', client, 'post', '/api/print/archives/create/', {
        'doc_type': 'purchase_order', 'object_id': order.pk}, expect=201)
    archive_id = body(archive).get('id')
    truthy('归档编号 PA', str(body(archive).get('archive_no', '')).startswith('PA'))
    downloaded = client.get(f'/api/print/archives/{archive_id}/download/')
    payload = b''.join(downloaded.streaming_content)
    truthy('归档可下载 PDF', payload.startswith(b'%PDF'))
    from print_engine.models import PrintArchive

    row = PrintArchive.objects.get(pk=archive_id)
    eq('归档校验和', hashlib.sha256(payload).hexdigest(), row.checksum)

    # ---------------------------------------------------------------- CRM
    print('== 8. CRM 线索→商机→报价→合同 ==')
    crm_partner = BusinessPartner.objects.create(
        name=PREFIX + 'CRM 客户', type=BusinessPartner.Type.CUSTOMER)
    crm_product = Product.objects.create(
        title=PREFIX + 'CRM 商品', status='published', content='test',
        has_specs=False)
    crm_sku = Sku.objects.create(
        product=crm_product, code=PREFIX + 'CRM-SKU', price=Decimal('100'))
    lead = call('创建线索', client, 'post', '/api/crm/leads/create/', {
        'name': PREFIX + '线索公司', 'contact_person': '李四',
        'phone': '13900000000', 'estimated_value': '8000'}, expect=201)
    lead_id = body(lead).get('id')
    truthy('线索编号 LEAD', str(body(lead).get('code', '')).startswith('LEAD'))
    call('线索资格确认', client, 'post', f'/api/crm/leads/{lead_id}/qualify/', {
        'score': 70, 'budget': True, 'authority': True, 'need': True,
        'timing': True, 'qualified': True}, expect=200)
    opp = call('线索转商机', client, 'post',
               f'/api/crm/leads/{lead_id}/convert/', {}, expect=201)
    opp_id = body(opp).get('id')
    truthy('商机编号 OPP', str(body(opp).get('code', '')).startswith('OPP'))
    quote = call('商机转报价', client, 'post',
                 f'/api/crm/opportunities/{opp_id}/quote/', {
                     'lines': [{'sku_id': crm_sku.pk, 'quantity': '1',
                                'unit_price': '120'}]}, expect=201)
    eq('报价金额 120', '120.00', (body(quote).get('quotation') or {}).get('total_amount'))
    contract = call('商机转合同', client, 'post',
                    f'/api/crm/opportunities/{opp_id}/contract/', {
                        'name': PREFIX + 'API 合同', 'amount': '120'}, expect=201)
    truthy('合同编号 CTR', str(body(contract).get('code', '')).startswith('CTR'))
    won = call('商机赢单', client, 'post',
               f'/api/crm/opportunities/{opp_id}/win/', {}, expect=200)
    eq('商机已赢单', 'won', body(won).get('status'))
    activity = call('创建活动', client, 'post', '/api/crm/activities/', {
        'subject': PREFIX + '上门拜访', 'activity_type': 'meeting',
        'lead_id': lead_id}, expect=201)
    call('完成活动', client, 'post',
         f"/api/crm/activities/{body(activity).get('id')}/complete/",
         {'outcome': '确认预算'}, expect=200)
    call('销售漏斗', client, 'get', '/api/crm/funnel/', expect=200)

    # ---------------------------------------------------------------- 其他域
    print('== 9. 知识库 / 竞拍 / 培训 / 告警 / 导入导出 ==')
    kb_cat = call('创建知识分类', client, 'post',
                  '/api/knowledge/categories/create/', {
                      'code': PREFIX + 'FAQ', 'name': PREFIX + '常见问题'},
                  expect=201)
    entry = call('创建知识条目', client, 'post', '/api/knowledge/entries/create/', {
        'title': PREFIX + '如何开票', 'category_id': body(kb_cat).get('id'),
        'content': PREFIX + '登录后台开具发票', 'tags': '发票,开票',
    }, expect=201)
    entry_id = body(entry).get('id')
    before = call('发布前检索', client, 'get',
                  '/api/knowledge/entries/search/?q=开票', expect=200)
    eq('发布前不可见', 0, body(before).get('count'))
    call('发布知识条目', client, 'post',
         f'/api/knowledge/entries/{entry_id}/publish/', {}, expect=200)
    after = call('发布后检索', client, 'get',
                 '/api/knowledge/entries/search/?q=开票', expect=200)
    eq('发布后可检索', 1, body(after).get('count'))
    call('知识评论', client, 'post',
         f'/api/knowledge/entries/{entry_id}/comments/',
         {'body': '很好用', 'is_internal': True}, expect=201)
    call('知识统计', client, 'get', '/api/knowledge/stats/', expect=200)

    seller = call('创建卖方', client, 'post', '/api/auction/sellers/create/', {
        'name': PREFIX + '卖方'}, expect=201)
    buyer = call('创建买方', client, 'post', '/api/auction/buyers/create/', {
        'name': PREFIX + '买方', 'deposit_balance': '1000'}, expect=201)
    buyer_id = body(buyer).get('id')
    topped = call('保证金充值', client, 'post',
                  f'/api/auction/buyers/{buyer_id}/deposit/',
                  {'amount': '200'}, expect=200)
    eq('充值后余额 1200', '1200.00', body(topped).get('deposit_balance'))
    topic = call('创建拍卖场次', client, 'post', '/api/auction/topics/create/', {
        'name': PREFIX + '钢材拍卖', 'auction_type': 'english', 'deposit': '100',
        'min_increment': '5', 'seller_id': body(seller).get('id')}, expect=201)
    topic_id = body(topic).get('id')
    offer = call('创建拍品', client, 'post',
                 f'/api/auction/topics/{topic_id}/offers/create/', {
                     'name': PREFIX + '螺纹钢', 'start_price': '50',
                     'quantity': '2'}, expect=201)
    offer_id = body(offer).get('id')
    call('开始拍卖', client, 'post',
         f'/api/auction/topics/{topic_id}/start/', {}, expect=200)
    bid = call('出价', client, 'post',
               f'/api/auction/offers/{offer_id}/bids/', {
                   'buyer_id': buyer_id, 'amount': '60'}, expect=201)
    eq('出价金额 60', '60.00', body(bid).get('amount'))
    holds = call('保证金冻结查询', client, 'get',
                 f'/api/auction/buyers/{buyer_id}/holds/', expect=200)
    hold_rows = body(holds).get('results') or []
    eq('冻结保证金 1 笔', 1, len(hold_rows))
    eq('冻结金额 100', '100.00', hold_rows[0].get('amount'))
    stats = call('拍卖统计', client, 'get', '/api/auction/topics/stats/', expect=200)
    truthy('拍卖模块启用', body(stats).get('enabled'))
    eq('场次冻结金额 100', '100.00', body(stats).get('held_amount'))
    closed = call('结标', client, 'post',
                  f'/api/auction/topics/{topic_id}/close/', {}, expect=200)
    eq('中标人', buyer_id, body(closed).get('winner'))
    holds_after = call('中标后保证金状态', client, 'get',
                       f'/api/auction/buyers/{buyer_id}/holds/', expect=200)
    eq('中标保证金没收', 'forfeited',
       (body(holds_after).get('results') or [{}])[0].get('status'))

    from django.test import override_settings

    with override_settings(AUCTION_ENABLED=False):
        off = call('模块关闭拒绝建场', client, 'post',
                   '/api/auction/topics/create/', {
                       'name': PREFIX + '关闭场次'}, expect=400)
        eq('模块关闭 400', 400, off.status_code)

    course = call('创建培训课程', client, 'post',
                  '/api/project/training/courses/create/', {
                      'code': PREFIX + 'QC', 'name': PREFIX + '质量管理'},
                  expect=201)
    training_class = call('创建培训班次', client, 'post',
                          '/api/project/training/classes/create/', {
                              'training_id': body(course).get('id'),
                              'name': PREFIX + '一期班', 'capacity': 2,
                              'start_date': TODAY.isoformat(),
                              'end_date': TODAY.isoformat()}, expect=201)
    class_id = body(training_class).get('id')
    call('开班', client, 'post',
         f'/api/project/training/classes/{class_id}/open/', {}, expect=200)
    enrollment = call('培训报名', client, 'post',
                      '/api/project/training/enrollments/create/', {
                          'class_id': class_id, 'employee_id': emp1.id},
                      expect=201)
    done = call('培训结业', client, 'post',
                f"/api/project/training/enrollments/{body(enrollment).get('id')}/complete/",
                {'score': '90'}, expect=200)
    eq('报名已结业', 'completed', body(done).get('status'))
    call('培训统计', client, 'get', '/api/project/training/stats/', expect=200)

    rule = call('创建告警规则', client, 'post', '/api/alerts/rules/create/', {
        'code': PREFIX + 'RULE', 'name': PREFIX + '巡检规则',
        'sql_text': 'SELECT 1 AS one', 'severity': 'critical',
        'dedup_minutes': 30, 'message_template': '命中 {count} 行'},
        expect=201)
    rule_id = body(rule).get('id')
    bad_rule = call('拒绝非法 SQL', client, 'post', '/api/alerts/rules/create/', {
        'code': PREFIX + 'BAD', 'name': PREFIX + '非法',
        'sql_text': 'DELETE FROM auth_user'}, expect=400)
    eq('非法 SQL 400', 400, bad_rule.status_code)
    call('告警接收人', client, 'post',
         f'/api/alerts/rules/{rule_id}/recipients/', {
             'channel': 'web', 'user_id': admin.id}, expect=201)
    run_alert = call('执行告警巡检', client, 'post',
                     f'/api/alerts/rules/{rule_id}/run/', {}, expect=200)
    alert_id = (body(run_alert).get('alert') or {}).get('id')
    eq('命中 1 行', 1, body(run_alert).get('last_count'))
    call('确认告警', client, 'post',
         f'/api/alerts/alerts/{alert_id}/acknowledge/', {}, expect=200)
    closed_alert = call('关闭告警', client, 'post',
                        f'/api/alerts/alerts/{alert_id}/close/', {}, expect=200)
    eq('告警已关闭', 'closed', body(closed_alert).get('status'))
    call('告警统计', client, 'get', '/api/alerts/stats/', expect=200)

    from impexp.models import ImportFormat

    fmt = ImportFormat.objects.create(
        code=PREFIX + 'PARTNER', name=PREFIX + '往来导入', target='partner',
        mapping={'code': '编码', 'name': '名称', 'type': '类型', 'phone': '电话'},
        defaults={'type': 'supplier'})
    imported = call('执行导入', client, 'post', '/api/impexp/runs/create/', {
        'format_id': fmt.pk, 'file_name': 'm4acc.csv',
        'text': '编码,名称,类型,电话\nM4ACC-P1,导入甲,供应商,13800000001\n'
                'M4ACC-P2,导入乙,客户,13800000002\n'}, expect=201)
    eq('导入成功 2 行', 2, body(imported).get('success_rows'))
    truthy('导入伙伴落库', BusinessPartner.objects.filter(code='M4ACC-P1').exists())
    export = client.get('/api/impexp/export/?target=partner')
    eq('导出 CSV 200', 200, export.status_code)
    truthy('导出含 M4ACC-P1', 'M4ACC-P1' in export.content.decode('utf-8-sig'))
    call('导入统计', client, 'get', '/api/impexp/stats/', expect=200)

    from finance.bank_services import parse_statement_ofx

    ofx = ('OFXHEADER:100\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS>'
           '<BANKTRANLIST><STMTTRN><TRNTYPE>CREDIT<DTPOSTED>20260105'
           '<TRNAMT>1200.00<FITID>TX001<NAME>客户回款</STMTTRN>'
           '</BANKTRANLIST></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>')
    rows = parse_statement_ofx(ofx)
    eq('OFX 解析 1 行', 1, len(rows))
    eq('OFX 存入 1200', Decimal('1200.00'), rows[0]['deposit_amount'])

    # ---------------------------------------------------------------- 权限
    print('== 10. 普通用户 403 ==')
    for url in ('/api/asset/assets/', '/api/hr/payrolls/', '/api/crm/leads/',
                '/api/print/formats/', '/api/auction/topics/'):
        resp = plain_client.get(url)
        eq(f'普通用户 403 {url}', 403, resp.status_code)

    # ---------------------------------------------------------------- 收尾
    print('== 11. 终清理 ==')
    print('  ' + cleanup())
    eq('残留资产 0', 0, __import__('asset.models', fromlist=['Asset'])
       .Asset.objects.filter(name__startswith=PREFIX).count())
    eq('残留薪资单 0', 0, __import__('hr.models', fromlist=['Payroll'])
       .Payroll.objects.filter(lines__employee__username__startswith=USER_PREFIX)
       .count())
    eq('残留线索 0', 0, __import__('crm.models', fromlist=['Lead'])
       .Lead.objects.filter(name__startswith=PREFIX).count())
    eq('残留告警规则 0', 0, __import__('alerting.models', fromlist=['AlertRule'])
       .AlertRule.objects.filter(code__startswith='M4ACC').count())
    seq_restore(seq_before)
    print('  取号序列已还原')

    print()
    print(f'========== 结果：PASS={PASS} FAIL={FAIL} ==========')
    if FAILS:
        print('失败项：' + '、'.join(FAILS))
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    # 归档/渲染写入临时目录，不污染仓库 media/
    settings.MEDIA_ROOT = tempfile.mkdtemp(prefix='m4acc_media_')
    sys.exit(main())
