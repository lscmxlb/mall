from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse

def index(request):
    """Project root - show API status and available endpoints."""
    return JsonResponse({
        "status": "ok",
        "message": "Django API Server",
        "endpoints": {
            "admin": "/admin/",
            "users": "/api/users/",
            "roles": "/api/roles/",
            "audit": "/api/audit/",
            "articles": "/api/articles/",
            "products": "/api/products/",
            "orders": "/api/orders/",
            "batch": "/api/batch/",
            "workflow": "/workflow/",
            "api-management": "/api/api-management/",
            "data-visualization": "/api/data-visualization/",
            "merchants": "/api/merchants/",
            "merchant-console": "/api/merchant/",
            "media": "/api/media/",
            "settlement": "/api/settlement/",
            "reviews": "/api/reviews/",
            "cart": "/api/cart/",
            "aftersale": "/api/aftersale/",
            "admin-panel": "/api/admin/",
            "dashboard": "/api/data-visualization/dashboard/",
            "brand": "/api/brand/",
            "warehouse": "/api/warehouse/",
            "express": "/api/express/",
            "notifications": "/api/notifications/",
            "mobile": "/api/mobile/",
            "diy": "/api/diy/",
            "form": "/api/form/",
            "plugins": "/api/service-plugins/market/",
            "i18n": "/api/i18n/",
            "appnav": "/api/appnav/",
            "storage": "/api/storage/",
            "finance": "/api/finance/",
            "common": "/api/common/",
            "pricing": "/api/pricing/",
            "procurement": "/api/procurement/",
            "sales": "/api/sales/",
            "trade": "/api/trade/",
            "service-plugins": "/api/service-plugins/",
        }
    })

urlpatterns = [
    path('api/display/', include('display.urls')),
    path('api/interaction/', include('interaction.urls')),
    path('api/store/', include('store.urls')),
    path('api/orders/', include('orders.urls_p2')),
    # P3 app URLs
    path('api/diy/', include('diy.urls')),
    path('api/forms/', include('form.urls_public')),
    path('api/form/', include('form.urls')),
    path('api/appnav/', include('appnav.urls')),
    path('api/storage/', include('storage.urls')),
    # P4 app URLs
    path('api/', include('coupon.urls')),
    path('api/', include('link.urls')),
    path('api/', include('screening.urls')),
    path('', index, name='index'),
    path('admin/', admin.site.urls),
    path('auth/', include('rest_framework.urls')),
    path('api/auth/', include('authentication.urls')),
    path('api/users/', include('users.urls')),
    path('api/users/', include('users.urls_p1')),
    path('api/i18n/', include('users.urls_i18n')),
    path('api/roles/', include('roles.urls')),
    path('api/audit/', include('audit.urls')),
    path('api/articles/', include('articles.urls')),
    path('api/products/', include('products.urls')),
    path('api/products/', include('products.urls_p1')),
    path('api/products/', include('products.urls_p2')),
    path('api/regions/', include('regions.urls')),
    path('api/water/', include('water.urls')),
    path('api/water-delivery/', include('water_delivery.urls')),
    path('api/water-split/', include('water_split.urls')),
    path('api/stored-cards/', include('stored_card.urls')),
    path('api/distribution/', include('distribution.urls')),
    path('api/water-orders/', include('water_orders.urls')),
    path('api/orders/', include('orders.urls')),
    path('api/orders/', include('orders.urls_p1')),
    path('api/batch/', include('batch.urls')),
    path('api/batch/', include('batch.urls_p1')),
    path('api/brand/', include('brand.urls')),
    path('api/warehouse/', include('warehouse.urls')),
    path('api/express/', include('express.urls')),
    path('api/content/', include('content.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('workflow/', include('workflow.urls')),
    path('api/workflow/', include('workflow.urls_api')),
    path('api/workflow/', include('workflow.urls_approval')),
    path('api/api-management/', include('api_management.urls')),
    path('api/data-visualization/', include('data_visualization.urls')),
    path('api/merchants/', include('merchants.urls')),
    path('api/merchant/', include('merchants.urls_console')),
    path('api/media/', include('listings.urls_media')),
    path('api/settlement/', include('settlement.urls')),
    path('api/reviews/', include('reviews.urls')),
    path('', include('cart.urls')),
    path('', include('orders.urls_aftersale')),
    path('api/', include('orders.urls_pay')),
    path('', include('users.urls_admin')),
    # P5 URLs
    path('api/', include('orders.urls_p5')),
    # Phase 0 URLs
    path('api/finance/', include('finance.urls')),
    path('api/common/', include('common_doc.urls')),
    path('api/accounting/', include('accounting.urls')),
    # Phase 2 URLs
    path('api/partners/', include('partners.urls')),
    path('api/purchase/', include('purchase.urls')),
    # M3 价格主数据
    path('api/pricing/', include('pricing.urls')),
    # M3 采购申请与询价
    path('api/procurement/', include('procurement.urls')),
    path('api/sales/', include('sales.urls')),
    # M6-1 大宗交易 T1
    path('api/trade/', include('trade.urls')),
    # Phase 3 URLs
    path('api/production/', include('production.urls')),
    # M4-2 项目 + 工时费用
    path('api/project/', include('project.urls')),
    # M4-3 资产 + 折旧
    path('api/asset/', include('asset.urls')),
    # M4-5 打印引擎与归档
    path('api/print/', include('print_engine.urls')),
    path('api/crm/', include('crm.urls')),
    # M4-7 HR 薪资
    path('api/hr/', include('hr.urls')),
    # M4-8 请求工单与 SLA
    path('api/request/', include('request.urls')),
    # M4-9 绩效与 SLA
    path('api/performance/', include('performance.urls')),
    # M4-10 知识库
    path('api/knowledge/', include('knowledge.urls')),
    # M4-11 竞价拍卖
    path('api/auction/', include('auction.urls')),
    # M4-13 告警规则与通知
    path('api/alerts/', include('alerting.urls')),
    # M4-14 数据导入导出
    path('api/impexp/', include('impexp.urls')),
    # M5-3 移动 ERP 基座（uniapp 登录态/工作台/扫码）
    path('api/mobile/', include('mobile_erp.urls')),
    # 插件层（D25）：外部回调等租户平面入口
    path('api/service-plugins/', include('service_plugins.urls')),
    # Platform console (control plane)
    path('console/api/', include('console.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
