from django.contrib import admin

from .models import (
    MemberCard,
    MemberCardBatch,
    StoredCard,
    StoredCardBatch,
    StoredCardFace,
    StoredCardReward,
)


@admin.register(StoredCardFace)
class StoredCardFaceAdmin(admin.ModelAdmin):
    list_display = ('name', 'face_value', 'sale_price', 'reward_ratio', 'product', 'status')
    list_filter = ('status',)
    search_fields = ('name',)


@admin.register(StoredCardBatch)
class StoredCardBatchAdmin(admin.ModelAdmin):
    list_display = ('batch_no', 'face', 'face_value', 'total', 'owner_name', 'reward_ratio', 'enabled_status', 'enable_time', 'expire_time')
    list_filter = ('enabled_status', 'face')
    search_fields = ('batch_no', 'owner_name')
    raw_id_fields = ('owner', 'operator')


@admin.register(StoredCard)
class StoredCardAdmin(admin.ModelAdmin):
    list_display = ('card_no', 'source', 'batch', 'face_value', 'status', 'pay_user', 'redeem_user', 'expire_time')
    list_filter = ('status', 'source', 'face')
    search_fields = ('card_no', 'pay_order_id', 'key_hash')
    raw_id_fields = ('batch', 'pay_user', 'redeem_user', 'face')


@admin.register(StoredCardReward)
class StoredCardRewardAdmin(admin.ModelAdmin):
    list_display = ('card_no', 'owner_name', 'face_value', 'reward_ratio', 'reward_amount', 'customer', 'created_at')
    list_filter = ('batch',)
    search_fields = ('card_no', 'owner_name')
    raw_id_fields = ('card', 'batch', 'owner', 'customer')


@admin.register(MemberCardBatch)
class MemberCardBatchAdmin(admin.ModelAdmin):
    list_display = ('title', 'total_num', 'used_num', 'use_start_time', 'use_end_time', 'status', 'sort')
    list_filter = ('status',)
    search_fields = ('title',)


@admin.register(MemberCard)
class MemberCardAdmin(admin.ModelAdmin):
    list_display = ('card_number', 'batch', 'password_mask', 'use_user', 'use_time', 'status')
    list_filter = ('status', 'batch')
    search_fields = ('card_number',)
    raw_id_fields = ('batch', 'use_user')