"""插入测试数据"""
import os, django, random, uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.db import models as db_models

User = get_user_model()

# ── 1. 创建测试用户 ──
print('--- 创建用户 ---')
test_users = []
for i in range(1, 6):
    u, _ = User.objects.get_or_create(
        username=f'customer_{i}',
        defaults={
            'email': f'customer_{i}@test.com',
            'first_name': f'用户{i}',
        }
    )
    u.set_password('test123456')
    u.save()
    test_users.append(u)
    print(f'  user: {u.pk} - {u.username}')

# ── 2. 已有商户 ──
from merchants.models import Merchant, MerchantCategory, MerchantApplication

categories = list(MerchantCategory.objects.all())
merchants = list(Merchant.objects.all())

print(f'--- 已有商户 {len(merchants)} 个 ---')

# 补充更多商户
if len(merchants) < 8:
    names_data = [
        ('老李家川菜馆', 1, '成都市武侯区', '13800001001'),
        ('张记美发工作室', 2, '成都市锦江区', '13800001002'),
        ('安心家政服务中心', 3, '成都市高新区', '13800001003'),
        ('阳光教育咨询', 4, '成都市青羊区', '13800001004'),
        ('欢乐谷亲子乐园', 5, '成都市金牛区', '13800001005'),
        ('康健牙科诊所', 6, '成都市成华区', '13800001006'),
        ('力量健身俱乐部', 7, '成都市双流区', '13800001007'),
        ('便民洗衣店', 8, '成都市武侯区', '13800001008'),
    ]
    for name, cat_id, addr, phone in names_data:
        m, created = Merchant.objects.get_or_create(
            name=name,
            defaults={
                'slug': f'merchant-{name[:4]}'.replace(' ', ''),
                'description': f'{name}是一家专业的{name[:2]}服务提供商',
                'phone': phone,
                'status': 'approved',
                'category_id': cat_id,
                'owner': test_users[0],
                'address': addr,
                'city': '成都市',
                'rating': Decimal(str(round(random.uniform(3.5, 5.0), 1))),
                'order_count': random.randint(10, 500),
                'review_count': random.randint(5, 100),
            }
        )
        merchants.append(m)
        if created:
            print(f'  新增商户: {m.pk} - {m.name}')

# 确保有暂停和待审核状态的商户
if len(merchants) > 3:
    merchants[3].status = 'suspended'
    merchants[3].save()
    print(f'  设置暂停: {merchants[3].name}')
    if len(merchants) > 5:
        merchants[5].status = 'pending'
        merchants[5].save()
        print(f'  设置待审核: {merchants[5].name}')

# ── 3. 创建商品 ──
print('--- 创建商品 ---')
from products.models import Product
from content.models import Category

products = []
approved_merchants = [m for m in merchants if m.status == 'approved']

# 商品详细介绍模板
PRODUCT_CONTENT_TEMPLATES = {
    '健身': '''<p>为您打造专业级的健身体验，包含以下服务：</p>
<h3>🏋️ 器械区</h3>
<p>进口有氧器械50+台，力量器械专区，自由重量区，满足从新手到专业运动员的训练需求。</p>
<h3>🧘 团操课程</h3>
<p>瑜伽、普拉提、动感单车、搏击操、尊巴等20+种团操课程，每周更新课表，专业教练带练。</p>
<h3>💪 私教服务</h3>
<p>一对一私人定制训练计划，体测评估、减脂增肌、体态矫正、运动康复全方位指导。</p>
<h3>🚿 配套设施</h3>
<p>独立淋浴间、桑拿房、储物柜、饮水机、免费WiFi，训练后放松无忧。</p>
<p><strong>营业时间：</strong>06:00 - 23:00（全年无休）</p>
<p><strong>温馨提示：</strong>首次到店请在前台办理会员卡，携带运动装备及毛巾。</p>''',
    '洗衣': '''<p>专业洗涤护理，让您的衣物焕然一新：</p>
<h3>👔 精洗服务</h3>
<p>采用进口环保洗涤剂和柔顺剂，针对不同面料（棉、麻、丝、毛、化纤）采用专属洗涤方案，有效去污同时保护面料纤维。</p>
<h3>👗 特殊衣物护理</h3>
<ul>
<li>西装、礼服 —— 专业干洗 + 熨烫定型</li>
<li>丝绸、羊绒 —— 手洗精护</li>
<li>羽绒服 —— 专业水洗 + 烘干蓬松</li>
<li>鞋类清洗 —— 深度去污 + 杀菌除臭</li>
</ul>
<h3>🚚 取送服务</h3>
<p>支持线上下单，满3件免费上门取送，3-5天返还洁净衣物。</p>
<h3>✅ 品质保障</h3>
<p>每件衣物洗涤后独立包装，全程可追溯。如有洗损，全额赔付。</p>
<p><strong>营业时间：</strong>08:00 - 20:00</p>''',
    '牙科': '''<p>专业口腔健康服务，守护您和家人的笑容：</p>
<h3>🦷 基础治疗</h3>
<ul>
<li>龋齿充填 —— 进口树脂材料，一次补牙持久耐用</li>
<li>根管治疗 —— 显微根管技术，保留天然牙齿</li>
<li>拔牙 —— 微创无痛拔除（智齿、残根、多生牙）</li>
</ul>
<h3>✨ 美容修复</h3>
<ul>
<li>冷光美白 —— 30分钟提升3-8个色阶</li>
<li>全瓷贴面 —— 超薄瓷片，自然美观</li>
<li>烤瓷冠/全瓷冠 —— 恢复牙齿形态与功能</li>
</ul>
<h3>🔧 正畸种植</h3>
<p>隐形矫正（隐适美/时代天使）、金属托槽矫正、种植牙（韩国/瑞士/瑞典种植体），一站式口腔解决方案。</p>
<h3>👶 儿童齿科</h3>
<p>儿童涂氟、窝沟封闭、儿童早期矫治，贴心呵护宝宝牙齿健康。</p>
<p><strong>营业时间：</strong>09:00 - 18:00（周一至周日）</p>
<p><strong>预约方式：</strong>在线预约或电话预约，到院免排队</p>''',
    '欢乐谷': '''<p>亲子欢乐时光，从这里开始：</p>
<h3>🎡 游乐设施</h3>
<ul>
<li>迷你摩天轮 —— 适合3-12岁小朋友，安全缓慢，俯瞰整个乐园</li>
<li>旋转木马 —— 经典双层木马，梦幻灯光，拍照打卡圣地</li>
<li>儿童过山车 —— 低龄友好型，速度适中，刺激但安全</li>
<li>水上乐园 —— 夏季开放，水上滑梯、造浪池、漂流河</li>
</ul>
<h3>🎪 互动体验</h3>
<p>萌宠乐园（喂食羊驼、兔子）、DIY手工坊（陶艺、绘画、烘焙）、沙池寻宝、泡泡派对等每日主题活动。</p>
<h3>🍦 餐饮服务</h3>
<p>园区内设亲子餐厅，提供儿童营养套餐、冰淇淋、果汁等，环境温馨，适合家庭就餐。</p>
<p><strong>开放时间：</strong>09:00 - 18:00（夏季延长至20:00）</p>
<p><strong>门票说明：</strong>成人票包含陪同资格，1.2m以下儿童免票</p>''',
    '安心家政': '''<p>专业家政服务，让您省心每一天：</p>
<h3>🏠 日常保洁</h3>
<p>2小时/4小时/全天可选，服务范围：客厅、卧室、厨房、卫生间全面清洁，垃圾清理，物品归位。</p>
<h3>🧹 深度清洁</h3>
<ul>
<li>厨房油污 —— 油烟机、灶台、墙面深度去油</li>
<li>卫生间 —— 瓷砖、马桶、淋浴间杀菌除垢</li>
<li>玻璃窗 —— 内外双面清洁，不留水痕</li>
</ul>
<h3>👶 月嫂育儿</h3>
<p>持证月嫂24小时陪护，新生儿护理、产妇月子餐、母乳喂养指导、婴儿抚触。</p>
<h3>🍳 烹饪服务</h3>
<p>上门做饭，可定制家常菜、月子餐、宝宝辅食、宴请大餐。</p>
<p><strong>服务时间：</strong>07:00 - 20:00（可预约上门时间）</p>
<p><strong>服务保障：</strong>所有服务人员实名认证、健康体检、购买服务保险</p>''',
    '川菜': '''<p>正宗川菜，麻辣鲜香，回味无穷：</p>
<h3>🌶️ 招牌菜品</h3>
<ul>
<li>水煮鱼 —— 活鱼现杀，麻辣沸腾，鲜嫩爽滑</li>
<li>宫保鸡丁 —— 经典川菜代表，花生酥脆，甜辣适中</li>
<li>回锅肉 —— 蒜苗爆炒，肥而不腻，下饭神器</li>
<li>毛血旺 —— 血旺、毛肚、午餐肉、豆芽一锅出</li>
<li>夫妻肺片 —— 牛心牛舌秘制红油，凉菜首选</li>
</ul>
<h3>🍲 火锅/干锅</h3>
<p>提供川味火锅、干锅鸡、干锅虾等锅底，麻辣锅底可选微辣/中辣/特辣。</p>
<h3>📦 外卖配送</h3>
<p>支持线上下单，3公里内免费配送，包装密封防漏。</p>
<p><strong>营业时间：</strong>10:00 - 22:00</p>
<p><strong>订座电话：</strong>支持在线预约包厢</p>''',
    '美容': '''<p>精致美容护理，焕发自信美丽：</p>
<h3>💆 面部护理</h3>
<ul>
<li>深层清洁 —— 去除角质、清理黑头、补水保湿</li>
<li>美白淡斑 —— 光子嫩肤、果酸焕肤、VC导入</li>
<li>抗衰紧致 —— 射频提拉、胶原蛋白导入、眼部护理</li>
</ul>
<h3>💅 美甲美睫</h3>
<p>日式美甲款式200+，可自带图片定制。嫁接睫毛（自然款/浓密款），持久度2-3周。</p>
<h3>💇 美发造型</h3>
<p>剪发、烫发、染发、护理，资深发型师一对一设计。</p>
<h3>🎁 会员福利</h3>
<p>充值享额外赠送，生日月免费护理一次，推荐新客返利。</p>
<p><strong>营业时间：</strong>10:00 - 21:00</p>
<p><strong>温馨提示：</strong>建议提前预约，到店免等候</p>''',
    '餐厅': '''<p>用心烹饪，用心服务：</p>
<h3>🍽️ 特色菜品</h3>
<p>精选时令食材，融合地方特色与创意烹饪手法，为您呈现每一道用心制作的菜肴。</p>
<h3>🥗 健康理念</h3>
<p>低盐、少油、无添加味精，所有食材每日新鲜采购，保证新鲜品质。</p>
<h3>📦 外卖服务</h3>
<p>线上点餐，快速配送，工作餐、团餐可预约定时送达。</p>
<p><strong>营业时间：</strong>10:00 - 21:00</p>''',
}


def _get_product_content(title: str) -> str:
    """根据商户名称匹配商品详细介绍模板"""
    keyword_map = {
        '健身': PRODUCT_CONTENT_TEMPLATES['健身'],
        '洗衣': PRODUCT_CONTENT_TEMPLATES['洗衣'],
        '牙科': PRODUCT_CONTENT_TEMPLATES['牙科'],
        '欢乐谷': PRODUCT_CONTENT_TEMPLATES['欢乐谷'],
        '安心家政': PRODUCT_CONTENT_TEMPLATES['安心家政'],
        '川菜': PRODUCT_CONTENT_TEMPLATES['川菜'],
        '美容': PRODUCT_CONTENT_TEMPLATES['美容'],
        '餐厅': PRODUCT_CONTENT_TEMPLATES['餐厅'],
    }
    for keyword, content in keyword_map.items():
        if keyword in title:
            return content
    return f'{title}详情'


for m in approved_merchants:
    items = [
        (f'{m.name} - 基础服务', f'SKU-BASIC-{m.id}', 29.9, f'product-basic-{m.id}'),
        (f'{m.name} - 标准服务', f'SKU-STD-{m.id}', 59.9, f'product-std-{m.id}'),
        (f'{m.name} - 高级服务', f'SKU-PREM-{m.id}', 99.9, f'product-prem-{m.id}'),
    ]
    for title, sku, price, slug in items:
        p, created = Product.objects.get_or_create(
            merchant=m, sku=sku,
            defaults={
                'title': title,
                'slug': slug,
                'content': _get_product_content(title),
                'status': 'published',
                'price': Decimal(str(price)),
                'original_price': Decimal(str(round(price * 1.5, 2))),
                'stock': random.randint(50, 200),
            }
        )
        products.append(p)
        if created:
            print(f'  新增商品: {p.pk} - {p.title} ¥{p.price}')

# ── 4. 创建订单 ──
print('--- 创建订单 ---')
from orders.models import Order, OrderItem

now = timezone.now()
statuses = ['pending', 'confirmed', 'completed', 'cancelled', 'refunded']

order_prefix = f"ORD{int(now.timestamp())}"
for i in range(1, 21):
    m = random.choice(approved_merchants)
    u = random.choice(test_users)
    p = random.choice([p for p in products if p.merchant == m] or products[:1])
    created = now - timedelta(days=random.randint(1, 60), hours=random.randint(0, 23))
    status = random.choice(statuses)
    qty = random.randint(1, 3)
    amt = float(p.price) * qty

    o = Order.objects.create(
        order_number=f'{order_prefix}{str(i).zfill(6)}',
        user=u,
        merchant=m,
        status=status,
        total_amount=Decimal(str(round(amt, 2))),
        final_amount=Decimal(str(round(amt, 2))),
        payment_method='wechat',
        shipping_address=m.address or '测试地址',
        billing_address=m.address or '测试地址',
        created_at=created,
        updated_at=created + timedelta(hours=1),
    )
    OrderItem.objects.create(
        order=o,
        product=p,
        product_name=p.title,
        sku=p.sku,
        unit_price=p.price,
        quantity=qty,
        total_price=Decimal(str(round(amt, 2))),
    )
    if status == 'completed':
        m.order_count += 1
        m.save()
    print(f'  订单: {o.pk} {o.order_number} [{status}] ¥{o.total_amount} 商户:{m.name}')

# ── 5. 创建评价 ──
print('--- 创建评价 ---')
from reviews.models import Review

completed_orders = list(Order.objects.filter(status='completed').select_related('user', 'merchant'))
reply_texts = [
    '感谢您的好评，我们会继续努力！',
    '非常感谢您的支持，欢迎下次光临！',
    '感谢您的反馈，我们会不断改进的。',
    '谢谢您的认可，期待您的再次光临！',
]
review_texts = [
    '服务很好，非常满意！下次还会再来。',
    '环境不错，价格合理，推荐。',
    '整体体验一般，有待改进。',
    '非常好！超出预期，五星好评。',
    '服务态度好，效果也不错。',
    '一般般吧，没有想象中那么好。',
    '性价比很高，值得推荐给大家。',
]
for o in completed_orders[:15]:
    if not o.merchant:
        continue
    rating = random.choice([3, 3, 4, 4, 4, 5, 5, 5, 5])
    r = Review.objects.create(
        order=o,
        merchant=o.merchant,
        user=o.user,
        rating=rating,
        content=random.choice(review_texts),
        status=random.choice(['published'] * 8 + ['pending_review'] * 2),
        like_count=random.randint(0, 20),
    )
    if random.random() > 0.3:
        r.merchant_reply = random.choice(reply_texts)
        r.merchant_reply_at = timezone.now()
        r.save()
    print(f'  评价: {r.pk} {r.user.username} -> {r.merchant.name} {r.rating}星')

# 更新商户评分
for m in merchants:
    m_reviews = Review.objects.filter(merchant=m, status='published')
    if m_reviews:
        from django.db.models import Avg
        avg = m_reviews.aggregate(avg_rating=Avg('rating'))['avg_rating']
        if avg:
            m.rating = Decimal(str(round(float(avg), 2)))
            m.review_count = m_reviews.count()
            m.save()

# ── 6. 入驻申请 ──
print('--- 入驻申请 ---')
app_names = [
    ('小王快餐店', 1, 'pending', '我想开一个快餐店'),
    ('美丽美容院', 2, 'pending', '专业美容美发'),
    ('好帮手家政', 3, 'rejected', '家政服务'),
]
for name, cat_id, status, desc in app_names:
    a, created = MerchantApplication.objects.get_or_create(
        merchant_name=name,
        defaults={
            'applicant': test_users[0],
            'category_id': cat_id,
            'description': desc,
            'phone': '13900001001',
            'address': '成都市',
            'city': '成都市',
            'status': status,
        }
    )
    print(f'  申请: {a.pk} - {a.merchant_name} [{status}]')

# ── 7. 抽佣规则 ──
print('--- 抽佣规则 ---')
from settlement.models import CommissionRule
rules = [
    ('餐饮类', 1, Decimal('0.08'), Decimal('1'), True),
    ('美容美发', 2, Decimal('0.10'), Decimal('5'), True),
    ('家政保洁', 3, Decimal('0.05'), Decimal('2'), True),
    ('教育培训', 4, Decimal('0.06'), Decimal('3'), True),
    ('休闲娱乐', 5, Decimal('0.07'), Decimal('2'), True),
    ('医疗健康', 6, Decimal('0.04'), Decimal('10'), True),
    ('运动健身', 7, Decimal('0.09'), Decimal('5'), True),
    ('生活服务-通用', 8, Decimal('0.05'), Decimal('1'), True),
]
for name, cat_id, rate, min_amt, active in rules:
    r, created = CommissionRule.objects.get_or_create(
        name=name,
        defaults={
            'category_id': cat_id,
            'rate': rate,
            'min_amount': min_amt,
            'is_active': active,
            'effective_from': date.today().replace(month=1),
        }
    )
    if created:
        print(f'  规则: {r.pk} - {r.name} rate={r.rate*100}%')

# ── 8. 结算单 ──
print('--- 结算单 ---')
from settlement.models import Settlement

for m in approved_merchants:
    for month in range(1, 4):
        ps = date.today().replace(month=month, day=1)
        pe = ps.replace(day=28)
        total = Decimal(str(round(random.uniform(1000, 10000), 2)))
        commission = Decimal(str(round(float(total) * 0.05, 2)))
        refund = Decimal(str(round(random.uniform(0, 500), 2)))
        settlement_amt = total - commission - refund

        s, created = Settlement.objects.get_or_create(
            merchant=m,
            period_start=ps,
            period_end=pe,
            defaults={
                'total_sales': total,
                'platform_commission': commission,
                'refund_amount': refund,
                'settlement_amount': settlement_amt,
                'status': random.choice(['pending'] * 2 + ['confirmed', 'paid']),
                'notes': f'{m.name} {month}月结算',
            }
        )
        if created:
            print(f'  结算: {s.pk} {m.name} 销售¥{total} 抽佣¥{commission} 结算¥{settlement_amt} [{s.status}]')

# ── 9. 交易流水 ──
print('--- 交易流水 ---')
from settlement.models import Transaction

for m in approved_merchants[:5]:
    balance = Decimal('0')
    for i in range(random.randint(3, 8)):
        t = random.choice(['income', 'income', 'income', 'commission', 'refund', 'payout'])
        if t == 'income':
            amt = Decimal(str(round(random.uniform(20, 500), 2)))
        elif t == 'commission':
            amt = -Decimal(str(round(random.uniform(1, 25), 2)))
        elif t == 'refund':
            amt = -Decimal(str(round(random.uniform(20, 100), 2)))
        else:
            amt = -Decimal(str(round(random.uniform(500, 2000), 2)))
        balance += amt
        type_label = [x[1] for x in Transaction.TYPE_CHOICES if x[0] == t][0]
        Transaction.objects.create(
            merchant=m,
            type=t,
            amount=amt,
            balance=balance,
            description=f'{type_label} - 测试数据',
            created_at=now - timedelta(days=random.randint(0, 30)),
        )
    print(f'  {m.name}: 流水 {Transaction.objects.filter(merchant=m).count()} 条 余额¥{balance}')

# ── 汇总 ──
print('\n=== 数据汇总 ===')
print(f'用户: {User.objects.count()}')
print(f'商户: {Merchant.objects.count()}')
print(f'商品: {Product.objects.count()}')
print(f'订单: {Order.objects.count()}')
print(f'评价: {Review.objects.count()}')
print(f'入驻申请: {MerchantApplication.objects.count()}')
print(f'抽佣规则: {CommissionRule.objects.count()}')
print(f'结算单: {Settlement.objects.count()}')
print(f'交易流水: {Transaction.objects.count()}')
