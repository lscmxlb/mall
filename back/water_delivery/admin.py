from django.contrib import admin

from .models import (
    DeliveryFloorFee,
    DeliveryMan,
    DeliveryOrder,
    DeliveryOrderMan,
    LogisticsCompany,
    TicketVerify,
    Vehicle,
    VehicleBucketReturn,
    VehicleIncomeLog,
    VehicleInventory,
    VehicleLocation,
    VehicleRoutePoint,
)


@admin.register(LogisticsCompany)
class LogisticsCompanyAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'phone', 'status', 'store', 'division_uid')
    list_filter = ('status',)
    search_fields = ('company_name', 'phone')


@admin.register(DeliveryMan)
class DeliveryManAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'store', 'status', 'total_deliveries')
    list_filter = ('status', 'store')
    search_fields = ('name', 'phone')


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ('plate_no', 'vehicle_name', 'company', 'store', 'current_driver', 'status')
    list_filter = ('status', 'company', 'store', 'fence_enabled')
    search_fields = ('plate_no', 'vehicle_name')


class DeliveryOrderManInline(admin.TabularInline):
    model = DeliveryOrderMan
    extra = 0


@admin.register(DeliveryOrder)
class DeliveryOrderAdmin(admin.ModelAdmin):
    list_display = ('order_sn', 'user', 'store', 'delivery_man', 'total_buckets', 'status', 'created_at')
    list_filter = ('status', 'delivery_type', 'assign_type', 'region', 'store')
    search_fields = ('order_sn', 'address_name', 'address_phone', 'douyin_order_id')
    inlines = [DeliveryOrderManInline]


@admin.register(TicketVerify)
class TicketVerifyAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'ticket_account', 'verify_type', 'verify_buckets', 'store', 'verify_time')
    list_filter = ('verify_type', 'store')
    search_fields = ('user__username', 'verify_code')


@admin.register(DeliveryFloorFee)
class DeliveryFloorFeeAdmin(admin.ModelAdmin):
    list_display = ('delivery_order_sn', 'user', 'floor', 'has_elevator', 'fee_amount', 'status')
    list_filter = ('status', 'has_elevator')
    search_fields = ('delivery_order_sn', 'user__username')


@admin.register(VehicleInventory)
class VehicleInventoryAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'product_key', 'current_stock', 'empty_current')
    list_filter = ('vehicle',)
    search_fields = ('vehicle__plate_no', 'product_name')


@admin.register(VehicleBucketReturn)
class VehicleBucketReturnAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'quantity', 'status', 'submit_time', 'confirm_time')
    list_filter = ('status', 'vehicle')
    search_fields = ('vehicle__plate_no',)


@admin.register(VehicleIncomeLog)
class VehicleIncomeLogAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'income_type', 'quantity', 'unit_price', 'amount', 'income_date')
    list_filter = ('income_type', 'income_date', 'vehicle')
    search_fields = ('vehicle__plate_no',)


@admin.register(VehicleLocation)
class VehicleLocationAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'driver', 'latitude', 'longitude', 'record_time')


@admin.register(VehicleRoutePoint)
class VehicleRoutePointAdmin(admin.ModelAdmin):
    list_display = ('vehicle', 'driver', 'latitude', 'longitude', 'record_time')
    list_filter = ('vehicle',)
    date_hierarchy = 'record_time'