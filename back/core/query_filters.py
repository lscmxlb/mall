from django.core.exceptions import FieldDoesNotExist
from django.db.models import Q


def apply_query_filters(queryset, params, filter_fields=(), search_fields=()):
    """Apply exact filters and a keyword search without django-filter.

    Existing views declare ``filterset_fields`` and ``search_fields`` for
    django-filter, which is not installed in this project. This helper keeps
    those declarations useful for the admin UI.
    """
    for field_name in filter_fields or ():
        value = params.get(field_name)
        if value is None or value == '':
            continue
        try:
            model_field = queryset.model._meta.get_field(field_name.split('__')[0])
        except FieldDoesNotExist:
            model_field = None
        if model_field is not None and model_field.get_internal_type() == 'BooleanField':
            value = str(value).lower() in ('1', 'true', 'yes', 'on')
        queryset = queryset.filter(**{field_name: value})

    keyword = (
        params.get('keyword')
        or params.get('q')
        or params.get('search')
        or ''
    ).strip()
    if keyword and search_fields:
        condition = Q()
        for field_name in search_fields:
            condition |= Q(**{f'{field_name}__icontains': keyword})
        queryset = queryset.filter(condition)
    return queryset


class QueryFilterMixin:
    """Make legacy ``filterset_fields`` / ``search_fields`` actually work."""

    def get_queryset(self):
        return apply_query_filters(
            super().get_queryset(),
            self.request.query_params,
            getattr(self, 'filterset_fields', ()),
            getattr(self, 'search_fields', ()),
        )