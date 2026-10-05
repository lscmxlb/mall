from django.contrib import admin
from .models import (
    ApprovalFlow,
    ApprovalNode,
    ApprovalPolicy,
    ApprovalRecord,
    ApprovalLog,
    ApprovalAssignment,
)
from django import forms
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.contrib.admin.sites import AlreadyRegistered

class ApprovalNodeInline(admin.TabularInline):
    model = ApprovalNode
    extra = 1
    fields = ['name', 'order', 'node_type', 'user_id', 'role_id', 'required', 'timeout_days']
    readonly_fields = []

class ApprovalFlowAdmin(admin.ModelAdmin):
    list_display = ['name', 'description', 'is_active', 'created_by', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    inlines = [ApprovalNodeInline]
    ordering = ['-created_at']

class ApprovalRecordAdmin(admin.ModelAdmin):
    list_display = ['content_object', 'status', 'current_node', 'created_by', 'created_at']
    list_filter = ['status', 'created_at', 'flow']
    search_fields = ['content_object__title', 'content_object__name']
    readonly_fields = ['created_at', 'updated_at']
    
    def content_object(self, obj):
        return str(obj.content_object) if obj.content_object else 'N/A'
    content_object.short_description = '关联对象'

class ApprovalLogAdmin(admin.ModelAdmin):
    list_display = ['record', 'user', 'action', 'comment', 'created_at']
    list_filter = ['action', 'created_at']
    search_fields = ['record__content_object__title', 'user__username']
    readonly_fields = ['created_at']

class ApprovalAssignmentAdmin(admin.ModelAdmin):
    list_display = ['record', 'node', 'assigned_to', 'status', 'assigned_at', 'completed_at']
    list_filter = ['status', 'assigned_at']
    search_fields = ['record__content_object__title', 'assigned_to__username']

class ApprovalPolicyAdmin(admin.ModelAdmin):
    list_display = ['name', 'doc_type', 'condition', 'flow', 'priority', 'is_active']
    list_filter = ['doc_type', 'is_active']
    search_fields = ['name']


admin.site.register(ApprovalFlow, ApprovalFlowAdmin)
admin.site.register(ApprovalPolicy, ApprovalPolicyAdmin)
admin.site.register(ApprovalRecord, ApprovalRecordAdmin)
admin.site.register(ApprovalLog, ApprovalLogAdmin)
admin.site.register(ApprovalAssignment, ApprovalAssignmentAdmin)

# 注册自定义用户模型（如果需要）
try:
    from users.models import User as CustomUser
    class CustomUserAdminForm(forms.ModelForm):
        class Meta:
            model = CustomUser
            fields = '__all__'
    
    @admin.register(CustomUser)
    class CustomUserAdmin(admin.ModelAdmin):
        form = CustomUserAdminForm
        list_display = ['username', 'email', 'is_active', 'date_joined']
        list_filter = ['is_active', 'date_joined']
        search_fields = ['username', 'email']
except (ImportError, AlreadyRegistered):
    pass