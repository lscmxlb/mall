from django.contrib import admin

from .models import NumberRule


@admin.register(NumberRule)
class NumberRuleAdmin(admin.ModelAdmin):
    list_display = ['biz_type', 'name', 'prefix', 'date_pattern', 'seq_length', 'seq', 'is_active']
    list_filter = ['is_active']
    search_fields = ['biz_type', 'name']
