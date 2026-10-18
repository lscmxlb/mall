from django.db import migrations, models


LANGUAGES = [
    ('zh-CN', '简体中文', True, 0),
    ('en-US', 'English', False, 10),
]

# 源文案 → 英文翻译。默认语言（zh-CN）直接使用源文案，无需翻译记录。
CORE_MESSAGES = {
    '首页': 'Home',
    '分类': 'Categories',
    '购物车': 'Cart',
    '我的': 'Me',
    '搜索': 'Search',
    '全部': 'All',
    '更多': 'More',
    '加载中': 'Loading',
    '加载失败': 'Failed to load',
    '暂无数据': 'No data',
    '确定': 'OK',
    '取消': 'Cancel',
    '保存': 'Save',
    '保存成功': 'Saved successfully',
    '删除': 'Delete',
    '编辑': 'Edit',
    '新增': 'Add',
    '创建': 'Create',
    '更新': 'Update',
    '提交': 'Submit',
    '提交成功': 'Submitted successfully',
    '返回': 'Back',
    '关闭': 'Close',
    '重置': 'Reset',
    '导出': 'Export',
    '导入': 'Import',
    '刷新': 'Refresh',
    '复制': 'Copy',
    '复制成功': 'Copied',
    '操作': 'Actions',
    '状态': 'Status',
    '名称': 'Name',
    '描述': 'Description',
    '类型': 'Type',
    '排序': 'Sort order',
    '启用': 'Enabled',
    '停用': 'Disabled',
    '是': 'Yes',
    '否': 'No',
    '时间': 'Time',
    '创建时间': 'Created at',
    '更新时间': 'Updated at',
    '备注': 'Notes',
    '详情': 'Details',
    '查看': 'View',
    '预览': 'Preview',
    '下载': 'Download',
    '上传': 'Upload',
    '登录': 'Sign in',
    '退出登录': 'Sign out',
    '用户名': 'Username',
    '密码': 'Password',
    '手机号': 'Phone number',
    '邮箱': 'Email',
    '记住我': 'Remember me',
    '忘记密码': 'Forgot password',
    '注册': 'Sign up',
    '个人中心': 'Profile',
    '收货地址': 'Shipping address',
    '我的订单': 'My orders',
    '全部订单': 'All orders',
    '待付款': 'Pending payment',
    '待发货': 'To ship',
    '待收货': 'To receive',
    '已完成': 'Completed',
    '已取消': 'Cancelled',
    '退款/售后': 'Refunds / After-sales',
    '优惠券': 'Coupons',
    '积分': 'Points',
    '收藏': 'Favorites',
    '客服': 'Customer service',
    '设置': 'Settings',
    '语言': 'Language',
    '简体中文': 'Simplified Chinese',
    'English': 'English',
    '商品详情': 'Product details',
    '加入购物车': 'Add to cart',
    '立即购买': 'Buy now',
    '立即结算': 'Checkout',
    '合计': 'Total',
    '小计': 'Subtotal',
    '运费': 'Shipping',
    '实付款': 'Amount paid',
    '提交订单': 'Place order',
    '确认订单': 'Confirm order',
    '订单详情': 'Order details',
    '订单号': 'Order number',
    '支付方式': 'Payment method',
    '微信支付': 'WeChat Pay',
    '支付宝': 'Alipay',
    '余额支付': 'Balance payment',
    '库存': 'Stock',
    '价格': 'Price',
    '数量': 'Quantity',
    '规格': 'Specifications',
    '品牌': 'Brand',
    '评价': 'Reviews',
    '销量': 'Sales',
    '新品': 'New arrivals',
    '热销': 'Best sellers',
    '推荐': 'Recommended',
    '包邮': 'Free shipping',
    '管理后台': 'Admin console',
    '系统设置': 'System settings',
    '高级工具': 'Advanced tools',
    '表单设计器': 'Form designer',
    '插件市场': 'Plugin market',
    '多语言': 'Localization',
    'APP导航': 'App navigation',
    'DIY页面': 'DIY pages',
    '权限不足': 'Permission denied',
    '参数错误': 'Invalid parameters',
    '操作成功': 'Operation succeeded',
    '操作失败': 'Operation failed',
    '网络异常，请稍后重试': 'Network error, please try again later',
    '表单不存在或未发布': 'Form does not exist or is not published',
    '语言不存在或未启用': 'Language not found or disabled',
}


def seed_i18n(apps, schema_editor):
    Language = apps.get_model('users', 'Language')
    TranslationKey = apps.get_model('users', 'TranslationKey')
    Translation = apps.get_model('users', 'Translation')

    for code, name, is_default, sort_order in LANGUAGES:
        Language.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'is_default': is_default,
                'is_active': True,
                'sort_order': sort_order,
            },
        )
    Language.objects.exclude(code='zh-CN').update(is_default=False)

    english = Language.objects.get(code='en-US')
    for source, target in CORE_MESSAGES.items():
        key, _ = TranslationKey.objects.get_or_create(
            key=source, defaults={'module': 'common'},
        )
        Translation.objects.update_or_create(
            key=key, language=english, defaults={'value': target},
        )


def unseed_i18n(apps, schema_editor):
    Language = apps.get_model('users', 'Language')
    TranslationKey = apps.get_model('users', 'TranslationKey')
    TranslationKey.objects.filter(key__in=list(CORE_MESSAGES)).delete()
    Language.objects.filter(code__in=[item[0] for item in LANGUAGES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0009_adminprofile_fix'),
    ]

    operations = [
        migrations.AlterField(
            model_name='translationkey',
            name='key',
            field=models.CharField(max_length=500, unique=True, verbose_name='翻译键'),
        ),
        migrations.RunPython(seed_i18n, unseed_i18n),
    ]
