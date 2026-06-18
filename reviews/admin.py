from django.contrib import admin
from .models import Review, ReviewLike


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['user', 'merchant', 'product', 'rating', 'status', 'like_count', 'created_at']
    list_filter = ['status', 'rating']
    search_fields = ['user__username', 'merchant__name', 'content']
    raw_id_fields = ['user', 'merchant', 'order', 'product']
    date_hierarchy = 'created_at'


@admin.register(ReviewLike)
class ReviewLikeAdmin(admin.ModelAdmin):
    list_display = ['user', 'review', 'created_at']
    raw_id_fields = ['user', 'review']
    date_hierarchy = 'created_at'
