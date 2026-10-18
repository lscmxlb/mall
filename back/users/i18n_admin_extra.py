"""表单设计器、插件市场、多语言管理后台补充文案（含动态模板）。"""

ADMIN_P3_MESSAGES = {
    '标识': 'Code',
    '设计': 'Design',
    '提交数据': 'Submissions',
    '发布': 'Publish',
    '申请开通': 'Apply',
    '配置凭证': 'Configure credentials',
    '请联系平台': 'Please contact the platform',
    '填写链接已复制': 'Fill-in link copied',
    '添加选项': 'Add option',
    '词条总数': 'Total keys',
    '默认语言直接使用源文案；其他语言缺失译文时自动回退源文案。':
        'The default language uses source text directly; other languages fall back to source text when a translation is missing.',
    '格式：{ "源文案": "译文" }，也支持 { "messages": { ... } }':
        'Format: { "source": "translation" }; { "messages": { ... } } is also supported',
    '共 {count} 条': '{count} item(s)',
    '链接已复制：{url}': 'Link copied: {url}',
    '将同时删除 {count} 条提交记录': 'This will also delete {count} submission(s)',
    '共 {total} 个表单': '{total} form(s)',
    '提交数据 - {name}': 'Submissions - {name}',
    '{label}（副本）': '{label} (copy)',
    '表单字段（{count}）': 'Form fields ({count})',
    '申请被驳回：{note}': 'Application rejected: {note}',
    '凭证：{mode}': 'Credential: {mode}',
    '缺少配置：{keys}': 'Missing configuration: {keys}',
    '申请开通 - {name}': 'Apply - {name}',
    '配置凭证 - {name}': 'Configure credentials - {name}',
    '请填写{label}': 'Please fill in {label}',
    '已保存 {count} 条翻译': 'Saved {count} translation(s)',
    'JSON 需为 {源文案: 译文}': 'JSON must be { "source": "translation" }',
    '导入 {saved} 条，新建词条 {created} 个': 'Imported {saved} translation(s), created {created} key(s)',
    '批量导入到 {lang}': 'Bulk import into {lang}',
    '阿里云短信': 'Alibaba Cloud SMS',
    '阿里云 OSS': 'Alibaba Cloud OSS',
    '银盛支付': 'Yinsheng Pay',
    '大鸿签电子签': 'Dahongqian E-signature',
    '抖音小店': 'Douyin Shop',
    '微信支付（服务商模式）：平台持有服务商资质，租户配置子商户号后启用小程序/JSAPI 支付与退款。':
        'WeChat Pay (service provider mode): the platform holds the provider qualification; tenants enable mini-program/JSAPI payments and refunds after configuring their sub-merchant ID.',
    '阿里云短信服务（验证码/订单通知），支持签名与模板配置。':
        'Alibaba Cloud SMS (verification codes/order notifications) with signature and template configuration.',
    '阿里云对象存储（商品图/文件托管）：平台共享 Bucket（按路径前缀隔离）或租户自有 Bucket。':
        'Alibaba Cloud Object Storage (product images/file hosting): shared platform bucket isolated by path prefix, or a tenant-owned bucket.',
    '银盛支付（租户自有商户号）。': 'Yinsheng Pay (tenant-owned merchant account).',
    '大鸿签电子合同签署（租户自有账号）。': 'Dahongqian e-contract signing (tenant-owned account).',
    '抖音自媒体渠道（租户自有店铺）：同步商品与上架/下架；一期为调试环境模拟，生产接入需抖音开放平台资质。':
        'Douyin social channel (tenant-owned shop): sync products and list/delist; phase one is a debug-environment simulation, production access requires Douyin Open Platform qualification.',
}
