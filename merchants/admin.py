from django.contrib import admin
from .models import MerchantCategory, Merchant, MerchantStaff, MerchantApplication


@admin.register(MerchantCategory)
class MerchantCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'parent', 'commission_rate', 'sort_order']
    list_filter = ['parent']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Merchant)
class MerchantAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'owner', 'status', 'rating', 'order_count', 'city', 'created_at']
    list_filter = ['status', 'category', 'city']
    search_fields = ['name', 'phone', 'license_number']
    raw_id_fields = ['owner', 'approved_by', 'logo', 'banner']
    date_hierarchy = 'created_at'


@admin.register(MerchantStaff)
class MerchantStaffAdmin(admin.ModelAdmin):
    list_display = ['user', 'merchant', 'role', 'created_at']
    list_filter = ['role']
    search_fields = ['user__username', 'merchant__name']
    raw_id_fields = ['user', 'merchant']


@admin.register(MerchantApplication)
class MerchantApplicationAdmin(admin.ModelAdmin):
    list_display = ['merchant_name', 'applicant', 'category', 'status', 'created_at', 'reviewed_at']
    list_filter = ['status', 'category']
    search_fields = ['merchant_name', 'applicant__username']
    raw_id_fields = ['applicant', 'reviewed_by', 'created_merchant']
    date_hierarchy = 'created_at'
