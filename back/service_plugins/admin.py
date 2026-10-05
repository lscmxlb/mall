from django.contrib import admin

from .models import PluginCallbackLog, ServicePlugin, TenantPlugin


@admin.register(ServicePlugin)
class ServicePluginAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'sort', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('code', 'name')


@admin.register(TenantPlugin)
class TenantPluginAdmin(admin.ModelAdmin):
    list_display = ('tenant', 'plugin', 'status', 'credential_mode', 'updated_at')
    list_filter = ('status', 'credential_mode')
    search_fields = ('tenant__code', 'plugin__code')


@admin.register(PluginCallbackLog)
class PluginCallbackLogAdmin(admin.ModelAdmin):
    list_display = ('plugin_code', 'tenant_code', 'domain', 'success', 'created_at')
    list_filter = ('plugin_code', 'success')
    search_fields = ('tenant_code', 'domain')
