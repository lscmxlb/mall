from django.contrib import admin

from .models import LegacyIdMap


@admin.register(LegacyIdMap)
class LegacyIdMapAdmin(admin.ModelAdmin):
    list_display = ('entity', 'legacy_id', 'target_id', 'updated_at')
    list_filter = ('entity',)
    search_fields = ('entity', 'legacy_id', 'target_id')
    readonly_fields = ('created_at', 'updated_at')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False