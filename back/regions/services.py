from .models import Region


def default_region():
    return Region.objects.filter(status=True).order_by('-is_default', 'id').first()


def resolve_region(city=None, region_id=None):
    """按显式地区 ID、城市名、默认地区依次解析。"""
    qs = Region.objects.filter(status=True)
    if region_id:
        region = qs.filter(pk=region_id).first()
        if region:
            return region
    if city:
        for region in qs.order_by('-is_default', 'id'):
            if city in (region.cities or []):
                return region
    return qs.order_by('-is_default', 'id').first()