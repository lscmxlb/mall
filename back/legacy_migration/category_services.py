"""旧 crmeb 商品分类导入与商品分类关系修复。"""

from collections import defaultdict

from django.db import transaction

from content.models import Category
from legacy_migration.models import LegacyIdMap
from legacy_migration.services import _as_int
from legacy_migration.sql_dump import load_dump
from products.models import Product

STORE_CATEGORY_ENTITY = 'store.category'
PRODUCT_ENTITY = 'products.product'
TAG_CATEGORY_ENTITY = 'content.category'
TABLES = ('eb_store_category', 'eb_store_product_cate')


def _category_name(row):
    text = str(row.get('cate_name') or '').strip()
    return (text or f"Legacy Category {row.get('id')}")[:100]


def _category_slug(legacy_id):
    return f'legacy-store-cat-{legacy_id}'


def _store_category(row):
    legacy_id = str(row.get('id'))
    mapping = LegacyIdMap.objects.filter(
        entity=STORE_CATEGORY_ENTITY, legacy_id=legacy_id,
    ).first()
    category = Category.objects.filter(pk=mapping.target_id).first() if mapping else None
    created = category is None
    if created:
        category = Category.objects.filter(slug=_category_slug(legacy_id)).first()
    if category is None:
        category = Category.objects.create(
            name=_category_name(row), slug=_category_slug(legacy_id),
        )
        created = True
    elif category.name != _category_name(row):
        category.name = _category_name(row)
        category.save(update_fields=['name'])
    LegacyIdMap.objects.update_or_create(
        entity=STORE_CATEGORY_ENTITY, legacy_id=legacy_id,
        defaults={'target_id': category.pk, 'note': ''},
    )
    return category, created


def _tag_categories():
    mappings = LegacyIdMap.objects.filter(entity=TAG_CATEGORY_ENTITY)
    return Category.objects.filter(pk__in=mappings.values('target_id'))


def _remove_tag_categories():
    removed = []
    skipped = []
    for category in _tag_categories():
        if Product.objects.filter(categories=category).exists():
            skipped.append({'id': category.pk, 'name': category.name, 'reason': '仍有商品引用'})
            continue
        if category.article_set.exists():
            skipped.append({'id': category.pk, 'name': category.name, 'reason': '仍有文章引用'})
            continue
        removed.append({'id': category.pk, 'name': category.name})
        LegacyIdMap.objects.filter(
            entity=TAG_CATEGORY_ENTITY, target_id=category.pk,
        ).delete()
        category.delete()
    return removed, skipped


def import_legacy_store_categories(dump_path, *, dry_run=False):
    """导入 eb_store_category，并按 eb_store_product_cate 重建商品分类关系。"""
    data, _ = load_dump(dump_path, TABLES)
    rows = data.get('eb_store_category', [])
    links = data.get('eb_store_product_cate', [])

    stats = {
        'categories_created': 0,
        'categories_updated': 0,
        'products_linked': 0,
        'products_cleared': 0,
        'tag_categories_removed': 0,
        'tag_categories_skipped': 0,
    }
    errors = []
    removed_tags = []
    skipped_tags = []

    with transaction.atomic():
        category_map = {}
        for row in rows:
            category, created = _store_category(row)
            category_map[_as_int(row.get('id'))] = category
            stats['categories_created' if created else 'categories_updated'] += 1

        for row in rows:
            parent_id = _as_int(row.get('pid'))
            if parent_id <= 0:
                continue
            category = category_map.get(_as_int(row.get('id')))
            parent = category_map.get(parent_id)
            if category and parent and category.parent_id != parent.pk:
                category.parent = parent
                category.save(update_fields=['parent'])

        links_by_product = defaultdict(set)
        for row in links:
            product_id = _as_int(row.get('product_id'))
            category = category_map.get(_as_int(row.get('cate_id')))
            if product_id > 0 and category is not None:
                links_by_product[product_id].add(category.pk)

        product_map = dict(
            LegacyIdMap.objects.filter(entity=PRODUCT_ENTITY)
            .values_list('legacy_id', 'target_id')
        )
        target_to_legacy = {target: _as_int(legacy) for legacy, target in product_map.items()}
        for product in Product.objects.filter(pk__in=target_to_legacy):
            legacy_id = target_to_legacy[product.pk]
            category_ids = links_by_product.get(legacy_id, set())
            current_ids = set(product.categories.values_list('pk', flat=True))
            if current_ids == category_ids:
                continue
            product.categories.set(category_ids)
            if category_ids:
                stats['products_linked'] += 1
            else:
                stats['products_cleared'] += 1

        removed_tags, skipped_tags = _remove_tag_categories()
        stats['tag_categories_removed'] = len(removed_tags)
        stats['tag_categories_skipped'] = len(skipped_tags)

        if dry_run:
            transaction.set_rollback(True)

    return {
        'dry_run': dry_run,
        'stats': stats,
        'removed_tag_categories': removed_tags,
        'skipped_tag_categories': skipped_tags,
        'errors': errors,
    }