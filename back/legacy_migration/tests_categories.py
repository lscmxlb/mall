import os
import tempfile

from django.test import TestCase

from content.models import Category
from products.models import Product

from .category_services import (
    PRODUCT_ENTITY, STORE_CATEGORY_ENTITY, TAG_CATEGORY_ENTITY,
    import_legacy_store_categories,
)
from .models import LegacyIdMap

STORE_CATEGORY_COLUMNS = [
    'id', 'pid', 'cate_name', 'sort', 'pic', 'is_show', 'visible_group',
    'add_time', 'big_pic',
]
PRODUCT_CATE_COLUMNS = ['id', 'product_id', 'cate_id', 'add_time', 'cate_pid', 'status']

CATEGORY_ROWS = [
    (1, 0, '花时达', 11, '', 0, 0, 1676271495, ''),
    (41, 0, '一桶好水', 99, '', 1, 0, 1782296304, ''),
    (1000, 41, '循环桶', 3, '', 1, 0, 1782978068, ''),
    (1001, 41, '瓶装水', 1, '', 1, 0, 1785319580, ''),
]
PRODUCT_CATE_ROWS = [
    (1, 101, 1000, 1782978068, 41, 1),
    (2, 101, 1001, 1785319580, 41, 1),
    (3, 101, 41, 1785319580, 41, 1),
]


def _dump(category_rows=CATEGORY_ROWS, link_rows=PRODUCT_CATE_ROWS):
    def ddl(table, columns):
        body = ',\n'.join(f'  `{column}` text' for column in columns)
        return f'CREATE TABLE `{table}` (\n{body}\n) ENGINE=InnoDB;\n'

    def insert(table, rows):
        values = ',\n'.join(
            '(' + ','.join('NULL' if v is None else f"'{v}'" for v in row) + ')'
            for row in rows
        )
        return f'INSERT INTO `{table}` VALUES {values};\n'

    return ''.join([
        ddl('eb_store_category', STORE_CATEGORY_COLUMNS),
        insert('eb_store_category', category_rows),
        ddl('eb_store_product_cate', PRODUCT_CATE_COLUMNS),
        insert('eb_store_product_cate', link_rows),
    ])


class LegacyCategoryImportTests(TestCase):
    def setUp(self):
        self.tag = Category.objects.create(name='客户性别', slug='legacy-cat-1')
        LegacyIdMap.objects.create(
            entity=TAG_CATEGORY_ENTITY, legacy_id='1', target_id=self.tag.pk,
        )
        self.product = Product.objects.create(title='旧商品', slug='legacy-product-101')
        self.product.categories.set([self.tag])
        LegacyIdMap.objects.create(
            entity=PRODUCT_ENTITY, legacy_id='101', target_id=self.product.pk,
        )
        self.local_product = Product.objects.create(title='本地商品', slug='local-product')
        self.local_category = Category.objects.create(name='本地分类', slug='local-category')
        self.local_product.categories.set([self.local_category])

        fd, self.dump_path = tempfile.mkstemp(suffix='.sql')
        os.close(fd)
        self.addCleanup(os.unlink, self.dump_path)
        with open(self.dump_path, 'w', encoding='utf-8') as fh:
            fh.write(_dump())

    def test_imports_hierarchy_and_rebuilds_product_links(self):
        result = import_legacy_store_categories(self.dump_path)
        self.assertEqual(result['errors'], [])
        self.assertEqual(result['stats']['categories_created'], 4)
        self.assertEqual(result['stats']['products_linked'], 1)
        self.assertEqual(result['stats']['tag_categories_removed'], 1)

        names = set(self.product.categories.values_list('name', flat=True))
        self.assertEqual(names, {'循环桶', '瓶装水', '一桶好水'})
        self.assertFalse(Category.objects.filter(pk=self.tag.pk).exists())
        self.assertFalse(
            LegacyIdMap.objects.filter(entity=TAG_CATEGORY_ENTITY).exists(),
        )

        loop = Category.objects.get(name='循环桶')
        self.assertEqual(loop.parent.name, '一桶好水')
        self.assertEqual(loop.slug, 'legacy-store-cat-1000')

        self.assertEqual(
            list(self.local_product.categories.values_list('name', flat=True)),
            ['本地分类'],
        )

    def test_idempotent(self):
        import_legacy_store_categories(self.dump_path)
        result = import_legacy_store_categories(self.dump_path)
        self.assertEqual(result['stats']['categories_created'], 0)
        self.assertEqual(result['stats']['categories_updated'], 4)
        self.assertEqual(Category.objects.filter(slug__startswith='legacy-store-cat-').count(), 4)

    def test_dry_run_rolls_back(self):
        result = import_legacy_store_categories(self.dump_path, dry_run=True)
        self.assertTrue(result['dry_run'])
        self.assertFalse(Category.objects.filter(slug__startswith='legacy-store-cat-').exists())
        self.assertTrue(Category.objects.filter(pk=self.tag.pk).exists())
        self.assertEqual(
            list(self.product.categories.values_list('name', flat=True)), ['客户性别'],
        )