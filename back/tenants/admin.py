from django.contrib import admin

from .models import DomainBinding, ModuleRegistry, Subscription, Tenant, TenantModule


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name', 'status', 'db_name', 'created_at')
    search_fields = ('code', 'name')


@admin.register(DomainBinding)
class DomainBindingAdmin(admin.ModelAdmin):
    list_display = ('id', 'domain', 'tenant', 'is_primary', 'verified', 'created_at')
    search_fields = ('domain',)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'tenant', 'domain', 'start_date', 'end_date', 'amount', 'status')


@admin.register(ModuleRegistry)
class ModuleRegistryAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'name', 'is_default_enabled', 'sort')


@admin.register(TenantModule)
class TenantModuleAdmin(admin.ModelAdmin):
    list_display = ('id', 'tenant', 'module', 'enabled', 'updated_at')
