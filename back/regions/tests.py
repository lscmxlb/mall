from django.test import TestCase

from .models import Region
from .services import resolve_region


class RegionResolutionTests(TestCase):
    def test_city_match_then_default(self):
        zz = Region.objects.create(name='郑州', code='ZZ', cities=['郑州市'], is_default=True)
        kf = Region.objects.create(name='开封', code='KF', cities=['开封市'])

        self.assertEqual(resolve_region(city='开封市').pk, kf.pk)
        self.assertEqual(resolve_region(city='未知市').pk, zz.pk)
        self.assertEqual(resolve_region(region_id=kf.pk).pk, kf.pk)

    def test_only_one_default(self):
        Region.objects.create(name='郑州', code='ZZ', is_default=True)
        kf = Region.objects.create(name='开封', code='KF', is_default=True)
        self.assertEqual(Region.objects.filter(is_default=True).count(), 1)
        self.assertTrue(Region.objects.get(pk=kf.pk).is_default)