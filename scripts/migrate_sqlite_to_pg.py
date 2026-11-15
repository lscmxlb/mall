"""SQLite → PostgreSQL 数据迁移（D29，spec §4.1）。

分三段执行，中间产物落在 back/archive_sqlite/<时间戳>/，SQLite 源文件只复制归档、不删不改：

    # 1) 导出：读 SQLite 双平面 + 各租户库，写 fixture 与校验清单 manifest.json
    python scripts/migrate_sqlite_to_pg.py dump

    # 2) 导入：建 PG 库 → migrate → loaddata → 重置序列 → 改写 Tenant.db_name
    #    需先起库：docker compose up -d postgres
    python scripts/migrate_sqlite_to_pg.py load

    # 3) 校验：逐库比对行数与关键聚合（金额/库存），不一致则非零退出
    python scripts/migrate_sqlite_to_pg.py verify

dump 强制 DB_ENGINE=sqlite3，load/verify 强制 DB_ENGINE=postgresql，无需手工切换环境变量。
load 幂等：重复执行会覆盖同主键记录（loaddata 语义），但请先确认目标库没有需要保留的新数据。
"""
import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACK_DIR = REPO_ROOT / 'back'
sys.path.insert(0, str(BACK_DIR))

# 关键聚合：跨库搬运后必须逐分核对的金额/数量字段
AGGREGATES = [
    ('orders.Order', 'final_amount'),
    ('purchase.PurchaseOrder', 'total_amount'),
    ('settlement.Settlement', 'settlement_amount'),
    ('warehouse.WarehouseGoods', 'quantity'),
]


def setup_django(engine):
    os.environ['DB_ENGINE'] = engine
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
    import django

    django.setup()


def app_labels_for(plane):
    from django.apps import apps

    from django_project.db_routers import CONTROL_APP_LABELS, SHARED_APP_LABELS

    installed = {cfg.label for cfg in apps.get_app_configs()}
    if plane == 'control':
        return sorted((CONTROL_APP_LABELS | SHARED_APP_LABELS) & installed)
    return sorted(installed - CONTROL_APP_LABELS)


def dump_exclusions():
    from django.apps import apps

    installed = {cfg.label for cfg in apps.get_app_configs()}
    # contenttypes / auth.Permission 用自然键，避免两库主键错位
    candidates = [('contenttypes', None), ('auth', 'Permission'), ('sessions', 'Session'), ('admin', 'LogEntry')]
    return [f'{app}.{model}' if model else app for app, model in candidates if app in installed]


def snapshot(alias, labels):
    """逐模型行数 + 关键聚合，作为导入后的比对基线。"""
    from django.apps import apps
    from django.db.models import Sum

    counts, aggregates = {}, {}
    for label in labels:
        for model in apps.get_app_config(label).get_models():
            if model._meta.abstract or model._meta.proxy:
                continue
            key = model._meta.label
            counts[key] = model.objects.using(alias).count()
    for key, field in AGGREGATES:
        if key.split('.')[0] not in set(labels):
            continue
        model = apps.get_model(key)
        total = model.objects.using(alias).aggregate(total=Sum(field))['total']
        aggregates[f'{key}.{field}'] = str(total) if total is not None else '0'
    return counts, aggregates


def dumpdata(alias, labels, dest):
    from django.core.management import call_command

    with dest.open('w', encoding='utf-8') as handle:
        call_command(
            'dumpdata', *labels,
            exclude=dump_exclusions(), database=alias,
            natural_foreign=True, natural_primary=True, indent=2,
            stdout=handle,
        )


def target_db_name(source_name):
    """SQLite 文件名 → PG 库名；基础库落到 POSTGRES_DB。"""
    if source_name == os.environ.get('SQLITE_DB_NAME', 'db.sqlite3'):
        return os.environ.get('POSTGRES_DB', 'mall_dev')
    return source_name[:-len('.sqlite3')] if source_name.endswith('.sqlite3') else source_name


def do_dump(outdir):
    from django.conf import settings
    from django.db import connections

    from tenants.models import Tenant
    from tenants.services import tenant_db

    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {'created_at': datetime.now().isoformat(timespec='seconds'), 'databases': {}}

    control_labels = app_labels_for('control')
    counts, aggregates = snapshot(settings.CONTROL_DB_ALIAS, control_labels)
    dumpdata(settings.CONTROL_DB_ALIAS, control_labels, outdir / 'control.json')
    control_file = Path(connections[settings.CONTROL_DB_ALIAS].settings_dict['NAME'])
    shutil.copy2(control_file, outdir / control_file.name)
    manifest['databases']['control'] = {
        'fixture': 'control.json', 'source_file': control_file.name,
        'counts': counts, 'aggregates': aggregates,
    }
    print(f'[control] {control_file.name} → control.json（{len(counts)} 个模型）')

    base_file = Path(connections[settings.TENANT_DB_ALIAS].settings_dict['NAME'])
    tenant_labels = app_labels_for('tenant')
    seen = set()
    for tenant in Tenant.objects.order_by('code'):
        source = Path(tenant.db_name)
        if not source.is_absolute():
            source = settings.BASE_DIR / source
        if source in seen:
            continue
        seen.add(source)
        if not source.exists():
            print(f'[跳过] {tenant.code}：源库不存在 {source}')
            continue
        with tenant_db(tenant):
            counts, aggregates = snapshot(settings.TENANT_DB_ALIAS, tenant_labels)
            fixture = f'tenant_{tenant.code}.json'
            dumpdata(settings.TENANT_DB_ALIAS, tenant_labels, outdir / fixture)
        shutil.copy2(source, outdir / source.name)
        manifest['databases'][f'tenant:{tenant.code}'] = {
            'fixture': fixture, 'source_file': source.name,
            'target_db_name': target_db_name(tenant.db_name),
            'counts': counts, 'aggregates': aggregates,
        }
        print(f'[{tenant.code}] {source.name} → {fixture}（{len(counts)} 个模型）')

    (outdir / 'manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8',
    )
    print(f'\n导出完成：{outdir}')
    print(f'SQLite 源文件已复制归档（原文件保留）：{len(seen) + 1} 个')
    return manifest


def reset_sequences(alias, labels):
    """loaddata 保留原主键，PG 序列不会自动前进，必须重置否则后续插入主键冲突。"""
    from django.apps import apps
    from django.core.management.color import no_style
    from django.db import connections

    conn = connections[alias]
    models = [m for label in labels for m in apps.get_app_config(label).get_models()]
    statements = conn.ops.sequence_reset_sql(no_style(), models)
    if not statements:
        return
    with conn.cursor() as cursor:
        for statement in statements:
            cursor.execute(statement)


def do_load(outdir):
    from django.conf import settings
    from django.core.management import call_command

    from tenants.models import Tenant
    from tenants.services import create_tenant_database, migrate_tenant, tenant_db

    manifest = json.loads((outdir / 'manifest.json').read_text(encoding='utf-8'))
    entries = manifest['databases']

    call_command('migrate', database=settings.CONTROL_DB_ALIAS, interactive=False, verbosity=0)
    call_command('loaddata', str(outdir / entries['control']['fixture']),
                 database=settings.CONTROL_DB_ALIAS, verbosity=0)
    reset_sequences(settings.CONTROL_DB_ALIAS, app_labels_for('control'))
    print('[control] 导入完成')

    tenant_labels = app_labels_for('tenant')
    for key, entry in entries.items():
        if not key.startswith('tenant:'):
            continue
        code = key.split(':', 1)[1]
        tenant = Tenant.objects.get(code=code)
        # fixture 里带的是 SQLite 文件名，PG 下必须改写为库名
        new_name = entry['target_db_name']
        if tenant.db_name != new_name:
            tenant.db_name = new_name
            tenant.save(update_fields=['db_name', 'updated_at'])
        created = create_tenant_database(tenant.db_name)
        migrate_tenant(tenant)
        with tenant_db(tenant):
            call_command('loaddata', str(outdir / entry['fixture']),
                         database=settings.TENANT_DB_ALIAS, verbosity=0)
            reset_sequences(settings.TENANT_DB_ALIAS, tenant_labels)
        print(f'[{code}] {"建库" if created else "库已存在"} {tenant.db_name} → 导入完成')

    print('\n导入完成，接着跑 verify 校验行数与聚合')
    return manifest


def do_verify(outdir):
    from decimal import Decimal

    from django.conf import settings

    from tenants.models import Tenant
    from tenants.services import tenant_db

    manifest = json.loads((outdir / 'manifest.json').read_text(encoding='utf-8'))
    failures = []
    # SQLite 的 Sum 走浮点、PG 走 numeric，统一到 4 位小数再比，避免尾差误报
    quantum = Decimal('0.0001')

    def amount(value):
        return Decimal(value).quantize(quantum)

    def compare(key, entry, alias, labels):
        counts, aggregates = snapshot(alias, labels)
        for model, expected in entry['counts'].items():
            actual = counts.get(model, 0)
            if actual != expected:
                failures.append(f'{key} {model} 行数 {actual} != 源 {expected}')
        for field, expected in entry['aggregates'].items():
            actual = aggregates.get(field, '0')
            if amount(actual) != amount(expected):
                failures.append(f'{key} {field} 聚合 {actual} != 源 {expected}')
        print(f'[{key}] 校验 {len(entry["counts"])} 个模型 / {len(entry["aggregates"])} 项聚合')

    compare('control', manifest['databases']['control'],
            settings.CONTROL_DB_ALIAS, app_labels_for('control'))
    tenant_labels = app_labels_for('tenant')
    for key, entry in manifest['databases'].items():
        if not key.startswith('tenant:'):
            continue
        with tenant_db(Tenant.objects.get(code=key.split(':', 1)[1])):
            compare(key, entry, settings.TENANT_DB_ALIAS, tenant_labels)

    if failures:
        print(f'\n校验失败 {len(failures)} 项：')
        for line in failures:
            print(f'  - {line}')
        return 1
    print('\n校验通过：行数与关键聚合全部一致')
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('phase', choices=['dump', 'load', 'verify'])
    parser.add_argument('--outdir', help='归档目录（默认 back/archive_sqlite/<时间戳>；load/verify 默认取最新一次）')
    args = parser.parse_args()

    archive_root = BACK_DIR / 'archive_sqlite'
    if args.outdir:
        outdir = Path(args.outdir).resolve()
    elif args.phase == 'dump':
        outdir = archive_root / datetime.now().strftime('%Y%m%d_%H%M%S')
    else:
        runs = sorted(p for p in archive_root.iterdir() if (p / 'manifest.json').exists())
        if not runs:
            parser.error(f'{archive_root} 下没有 dump 产物，请先执行 dump')
        outdir = runs[-1]

    setup_django('sqlite3' if args.phase == 'dump' else 'postgresql')
    print(f'== {args.phase} == 归档目录 {outdir}')
    if args.phase == 'dump':
        do_dump(outdir)
        return 0
    if args.phase == 'load':
        do_load(outdir)
        return 0
    return do_verify(outdir)


if __name__ == '__main__':
    sys.exit(main())
