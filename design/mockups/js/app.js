/* 管理后台 UI 设计稿 —— 静态渲染（无框架依赖），仅用于风格选型参考 */
(function () {
  const ICONS = {
    home: 'M3 11l9-8 9 8M5 10v9a2 2 0 002 2h3v-6h4v6h3a2 2 0 002-2v-9',
    chart: 'M4 20V10M10 20V4M16 20v-6M22 20H2',
    list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01',
    box: 'M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v9',
    tag: 'M20.6 13.4L12 22l-9-9V3h10l7.6 7.6a2 2 0 010 2.8zM7.5 8h.01',
    truck: 'M2 6h11v10H2zM13 9h4l3 3v4h-7M6 20a2 2 0 100-4 2 2 0 000 4M18 20a2 2 0 100-4 2 2 0 000 4',
    warehouse: 'M3 21V9l9-6 9 6v12M7 21v-8h10v8',
    wallet: 'M3 7h18v13H3zM3 7l3-4h12l3 4M16 13h3',
    users: 'M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8M22 21v-2a4 4 0 00-3-3.87',
    coupon: 'M3 5h18v6a2 2 0 000 4v4H3v-4a2 2 0 000-4zM12 5v14',
    drop: 'M12 3s6 6.5 6 10a6 6 0 01-12 0c0-3.5 6-10 6-10z',
    flow: 'M9 11l3 3 8-8M20 12v7a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h9',
    gear: 'M12 15a3 3 0 100-6 3 3 0 000 6M4 12h2M18 12h2M12 4v2M12 18v2M6.3 6.3l1.4 1.4M16.3 16.3l1.4 1.4M17.7 6.3l-1.4 1.4M7.7 16.3l-1.4 1.4',
    search: 'M11 19a8 8 0 100-16 8 8 0 000 16zM21 21l-4.3-4.3',
    bell: 'M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 01-3.4 0',
    plus: 'M12 5v14M5 12h14',
    down: 'M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4M7 10l5 5 5-5M12 15V3',
    filter: 'M22 3H2l8 9.5V19l4 2v-8.5z',
    cal: 'M3 5h18v16H3zM3 10h18M8 3v4M16 3v4',
    more: 'M12 13a1 1 0 100-2 1 1 0 000 2M19 13a1 1 0 100-2 1 1 0 000 2M5 13a1 1 0 100-2 1 1 0 000 2',
    warn: 'M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z',
    up: 'M12 19V5M5 12l7-7 7 7',
    right: 'M9 18l6-6-6-6',
    print: 'M6 9V3h12v6M6 18H4v-6h16v6h-2M8 14h8v7H8z',
    refresh: 'M21 12a9 9 0 11-2.6-6.4M21 3v6h-6',
    shop: 'M4 9h16v11H4zM4 9l2-5h12l2 5M9 20v-6h6v6',
  };

  const icon = (name, size = 16) =>
    `<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="${ICONS[name] || ICONS.list}"/></svg>`;

  const NAV = [
    {
      group: '经营分析', items: [
        { icon: 'home', label: '经营看板', key: 'dashboard' },
        { icon: 'chart', label: '销售报表' },
        { icon: 'chart', label: '利润分析' },
      ],
    },
    {
      group: '交易管理', items: [
        { icon: 'list', label: '订单管理', key: 'orders', count: 26 },
        { icon: 'drop', label: '售后工单', count: 8 },
        { icon: 'wallet', label: '结算对账' },
        { icon: 'coupon', label: '优惠活动' },
      ],
    },
    {
      group: '商品与库存', items: [
        { icon: 'box', label: '商品管理', key: 'products' },
        { icon: 'tag', label: '分类与规格' },
        { icon: 'warehouse', label: '库存查询', count: 12 },
        { icon: 'truck', label: '采购入库' },
        { icon: 'list', label: '出入库流水' },
      ],
    },
    {
      group: '桶装水业务', items: [
        { icon: 'drop', label: '送水订单' },
        { icon: 'coupon', label: '水卡管理' },
        { icon: 'truck', label: '配送调度' },
      ],
    },
    {
      group: '客户与组织', items: [
        { icon: 'users', label: '会员客户' },
        { icon: 'shop', label: '门店网点' },
        { icon: 'flow', label: '审批流程' },
      ],
    },
    {
      group: '系统设置', items: [
        { icon: 'gear', label: '参数配置' },
        { icon: 'list', label: '操作日志' },
      ],
    },
  ];

  const TOP_STATS = [
    { k: '今日 GMV', v: '¥86,420', d: '+12.6%', dir: 'up', foot: '昨日 ¥76,760' },
    { k: '今日订单', v: '318', d: '+8.4%', dir: 'up', foot: '待发货 42 单' },
    { k: '客单价', v: '¥271.7', d: '+3.1%', dir: 'up', foot: '环比 +¥8.2' },
    { k: '毛利率', v: '24.8%', d: '-1.2%', dir: 'down', foot: '桶装水占比上升' },
  ];

  const TREND = [42, 51, 47, 63, 58, 72, 66, 81, 76, 92, 88, 104, 97, 115, 108, 122, 131, 118, 142, 136, 152, 147, 163, 158, 171, 166, 182, 176, 194, 188];

  const CATS = [
    { name: '桶装水/饮用水', value: 38, color: 'var(--brand)' },
    { name: '休闲食品', value: 24, color: '#10b981' },
    { name: '日用百货', value: 18, color: '#f59e0b' },
    { name: '酒水饮料', value: 12, color: '#8b5cf6' },
    { name: '个护清洁', value: 8, color: '#0ea5e9' },
  ];

  const TODOS = [
    { t: '12 个 SKU 库存低于安全水位', s: '桶装水 550ml×24 桶 · 华东仓', v: '待补货', tag: 'danger', ico: 'warn', bg: '#fef2f2', fg: '#ef4444' },
    { t: '3 笔采购订单待收货', s: 'PO-2024-1187 · 农夫山泉经销商', v: '今天 16:00 前', tag: 'warning', ico: 'truck', bg: '#fffbeb', fg: '#f59e0b' },
    { t: '8 张售后工单待审核', s: '含 2 笔桶装水破损赔付', v: '超时 2 单', tag: 'danger', ico: 'drop', bg: '#fef2f2', fg: '#ef4444' },
    { t: '本月结算单待确认', s: '11 家入驻商 · 合计 ¥286,400', v: '剩余 3 天', tag: 'info', ico: 'wallet', bg: '#f0f9ff', fg: '#0ea5e9' },
    { t: '6 条采购价待审批', s: '价格涨幅均 > 5%', v: '待处理', tag: 'muted', ico: 'flow', bg: '#f1f5f9', fg: '#64748b' },
  ];

  const HOT = [
    { name: '农夫山泉天然水 550ml×24桶', sku: 'SKU-WT-0021', sold: 1286, amt: '¥77,160', st: 72 },
    { name: '怡宝纯净水 555ml×24桶', sku: 'SKU-WT-0013', sold: 934, amt: '¥46,700', st: 54 },
    { name: '百岁山天然矿泉水 570ml', sku: 'SKU-WT-0007', sold: 712, amt: '¥21,360', st: 31 },
    { name: '农夫山泉 1L×12 提', sku: 'SKU-WT-0034', sold: 648, amt: '¥35,640', st: 46 },
    { name: '可口可乐 330ml×24 罐', sku: 'SKU-DR-0102', sold: 520, amt: '¥28,600', st: 28 },
  ];

  const ORDER_STATS = [
    { k: '待付款', v: '46', c: 'warning' },
    { k: '待发货', v: '42', c: 'brand' },
    { k: '配送中', v: '128', c: 'info' },
    { k: '已完成', v: '2,614', c: 'success' },
    { k: '退款/售后', v: '26', c: 'danger' },
  ];

  const ORDERS = [
    { no: 'SO2024112300871', cust: '张海鹏', sub: '138****4021 · 企业客户', store: '浦东金桥店', goods: '桶装水 550ml×24桶 ×6', amt: '¥1,248.00', pay: '对公转账', st: '配送中', stc: 'info', time: '11-24 09:42' },
    { no: 'SO2024112300869', cust: '李思远', sub: '139****8810 · 普通会员', store: '徐汇漕河泾店', goods: '怡宝纯净水 555ml×24桶 ×3 + 湿巾×2', amt: '¥862.50', pay: '微信支付', st: '待发货', stc: 'brand', time: '11-24 09:31' },
    { no: 'SO2024112300864', cust: '陈美玲', sub: '136****2290 · 普通会员', store: '闵行七宝店', goods: '百岁山天然矿泉水 570ml ×24', amt: '¥720.00', pay: '支付宝', st: '待付款', stc: 'warning', time: '11-24 09:12' },
    { no: 'SO2024112300857', cust: '望湘园餐饮', sub: '021-5xxxx88 · 门店客户', store: '静安大悦城店', goods: '1L×12 提 ×15', amt: '¥3,225.00', pay: '月结', st: '已完成', stc: 'success', time: '11-24 08:55' },
    { no: 'SO2024112300851', cust: '王一鸣', sub: '150****7734 · 普通会员', store: '虹桥枢纽店', goods: '桶装水 550ml×24桶 ×2', amt: '¥416.00', pay: '微信支付', st: '配送中', stc: 'info', time: '11-24 08:40' },
    { no: 'SO2024112300846', cust: '赵慧敏', sub: '137****1123 · 普通会员', store: '杨浦五角场店', goods: '可口可乐 330ml×24罐 ×4', amt: '¥220.00', pay: '支付宝', st: '退款中', stc: 'danger', time: '11-24 08:22' },
    { no: 'SO2024112300838', cust: '恒信便利（连锁）', sub: '0755-8xxxx21 · 企业客户', store: '宝山万达店', goods: '混合品类 · 12 项', amt: '¥5,860.00', pay: '对公转账', st: '待发货', stc: 'brand', time: '11-24 08:05' },
    { no: 'SO2024112300831', cust: '周文杰', sub: '188****9987 · 普通会员', store: '长风大悦城店', goods: '怡宝纯净水 555ml×24桶 ×1', amt: '¥287.00', pay: '微信支付', st: '已完成', stc: 'success', time: '11-24 07:48' },
    { no: 'SO2024112300824', cust: '吴桂芳', sub: '139****5560 · 普通会员', store: '普陀真如店', goods: '农夫山泉 1L×12 提 ×3', amt: '¥825.00', pay: '微信支付', st: '配送中', stc: 'info', time: '11-24 07:30' },
  ];

  const AV = ['#2563eb', '#0d9488', '#f59e0b', '#8b5cf6', '#0ea5e9', '#e11d48', '#16a34a', '#7c3aed', '#db2777'];

  /* ---------- 图表 ---------- */
  const spark = (data, color) => {
    const w = 92, h = 30, max = Math.max.apply(null, data), min = Math.min.apply(null, data);
    const step = (w - 4) / (data.length - 1);
    const pts = data.map((d, i) => [2 + i * step, h - 3 - ((d - min) / (max - min || 1)) * (h - 8)]);
    const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const area = d + ` L${pts[pts.length - 1][0].toFixed(1)} ${h} L2 ${h} Z`;
    return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
      <path d="${area}" fill="${color}" opacity=".12"/>
      <path d="${d}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>`;
  };

  const areaChart = (data, color) => {
    color = color || 'var(--brand)';
    const W = 760, H = 250, PL = 46, PR = 16, PT = 18, PB = 30;
    const max = Math.max.apply(null, data) * 1.15;
    const iw = W - PL - PR, ih = H - PT - PB;
    const step = iw / (data.length - 1);
    const pts = data.map((d, i) => [PL + i * step, PT + ih - (d / max) * ih]);
    const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const smooth = 'M' + pts[0][0] + ' ' + pts[0][1] + ' ' + pts.slice(1).map((p, i) => {
      const prev = pts[i];
      const cx = (prev[0] + p[0]) / 2;
      return 'C' + cx.toFixed(1) + ' ' + prev[1].toFixed(1) + ' ' + cx.toFixed(1) + ' ' + p[1].toFixed(1) + ' ' + p[0].toFixed(1) + ' ' + p[1].toFixed(1);
    }).join(' ');
    const area = smooth + ` L${pts[pts.length - 1][0].toFixed(1)} ${PT + ih} L${PL} ${PT + ih} Z`;
    const ticks = [0, .25, .5, .75, 1];
    const grid = ticks.map(t => {
      const y = PT + ih - t * ih;
      return `<line class="grid-line" x1="${PL}" y1="${y.toFixed(1)}" x2="${W - PR}" y2="${y.toFixed(1)}"/>
              <text class="axis-label" x="${PL - 10}" y="${(y + 4).toFixed(1)}" text-anchor="end">${Math.round(max * t)}</text>`;
    }).join('');
    const xs = [0, 5, 10, 15, 20, 25, 29].map(i => `<text class="axis-label" x="${(PL + i * step).toFixed(1)}" y="${H - 8}" text-anchor="middle">11-${String(i + 1).padStart(2, '0')}</text>`).join('');
    return `<svg class="chart" viewBox="0 0 ${W} ${H}">
      <defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="${color}" stop-opacity=".28"/><stop offset="100%" stop-color="${color}" stop-opacity="0"/>
      </linearGradient></defs>
      ${grid}
      <path d="${area}" fill="url(#g1)"/>
      <path d="${smooth}" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round"/>
      <circle cx="${pts[pts.length - 1][0].toFixed(1)}" cy="${pts[pts.length - 1][1].toFixed(1)}" r="4" fill="${color}" stroke="#fff" stroke-width="2"/>
      ${xs}
    </svg>`;
  };

  const donut = (items) => {
    const R = 62, C = 2 * Math.PI * R, off = 0;
    const total = items.reduce((s, i) => s + i.value, 0);
    let acc = 0;
    const rings = items.map(i => {
      const len = (i.value / total) * C;
      const seg = `<circle cx="80" cy="80" r="${R}" fill="none" stroke="${i.color}" stroke-width="22"
        stroke-dasharray="${(len - 2).toFixed(1)} ${(C - len + 2).toFixed(1)}"
        stroke-dashoffset="${(-acc).toFixed(1)}" transform="rotate(-90 80 80)"/>`;
      acc += len;
      return seg;
    }).join('');
    return `<svg class="chart" viewBox="0 0 160 160" style="max-width:170px">
      <circle cx="80" cy="80" r="${R}" fill="none" stroke="var(--surface-3)" stroke-width="22"/>${rings}
      <text x="80" y="76" text-anchor="middle" font-size="20" font-weight="700" fill="var(--text)">¥86.4万</text>
      <text x="80" y="95" text-anchor="middle" font-size="11" fill="var(--text-3)">今日成交额</text>
    </svg>`;
  };

  /* ---------- 骨架 ---------- */
  const shell = (active, crumb, body) => `
    <div class="shell">
      <aside class="sider">
        <div class="sider-brand">
          <div class="sider-logo">云</div>
          <div>
            <div class="sider-name">云河优选</div>
            <div class="sider-sub">商贸管理后台</div>
          </div>
        </div>
        <div class="sider-tenant">
          <span class="dot"></span><b>总部门店</b><span>切换</span>
        </div>
        <nav class="nav">
          ${NAV.map(g => `
            <div class="nav-group">${g.group}</div>
            ${g.items.map(it => `
              <div class="nav-item ${it.key === active ? 'active' : ''}">
                ${icon(it.icon, 16)}<span>${it.label}</span>
                ${it.count ? `<span class="count">${it.count}</span>` : ''}
              </div>`).join('')}
          `).join('')}
        </nav>
      </aside>
      <div class="main">
        <header class="topbar">
          <div class="crumb">云河优选 <span>/</span> <b>${crumb}</b></div>
          <div class="search">${icon('search', 15)}<span>搜索订单、商品、门店…</span><kbd>⌘K</kbd></div>
          <div class="top-right">
            <div class="icon-btn">${icon('cal', 17)}</div>
            <div class="icon-btn">${icon('bell', 17)}<span class="badge"></span></div>
            <div class="user-chip">
              <div class="avatar">李</div>
              <div><div class="n">李文静</div><div class="r">运营总监</div></div>
            </div>
          </div>
        </header>
        ${body}
      </div>
    </div>`;

  const kpiCard = (k, idx) => {
    const c = ['#2563eb', '#0d9488', '#f59e0b', '#8b5cf6'][idx % 4];
    const dcls = k.dir === 'up' ? 'up' : k.dir === 'down' ? 'down' : 'flat';
    const arrow = k.dir === 'down' ? '↓' : '↑';
    return `<div class="kpi">
      <div class="k-label">${k.k}</div>
      <div class="k-value">${k.v}</div>
      <div class="k-foot"><span class="delta ${dcls}">${arrow} ${k.d}</span><span>${k.foot}</span></div>
      ${spark(TREND.slice(8 + idx * 3, 8 + idx * 3 + 14), c)}
    </div>`;
  };

  /* ---------- 页面：经营看板 ---------- */
  const dashboard = () => shell('dashboard', '经营看板', `
    <div class="page">
      <div class="page-head">
        <div>
          <h1>经营看板</h1>
          <p>数据更新于 11-24 10:05，覆盖 12 家门店与 1 个前置仓</p>
        </div>
        <div class="actions">
          <div class="seg"><span class="on">今日</span><span>近 7 天</span><span>近 30 天</span><span>本季</span></div>
          <button class="btn">${icon('refresh', 15)} 刷新</button>
          <button class="btn">${icon('down', 15)} 导出报表</button>
        </div>
      </div>

      <div class="alert warn" style="margin-bottom:14px">
        ${icon('warn', 16)}
        <span><b>12 个商品库存低于安全水位</b>，其中桶装水 550ml×24桶 缺口 340 桶，建议今日补单。</span>
        <span class="a-btn">去处理</span>
      </div>

      <div class="kpi-grid">${TOP_STATS.map(kpiCard).join('')}</div>

      <div class="grid-3">
        <div class="card">
          <div class="card-head">
            <h3>销售趋势</h3><span class="sub">近 30 天 GMV 与订单量</span>
            <div class="right"><span class="legend"><i style="background:var(--brand)"></i>GMV<b>¥86.4万</b></span></div>
          </div>
          <div class="card-body">${areaChart(TREND, 'var(--brand)')}</div>
        </div>
        <div class="card">
          <div class="card-head"><h3>类目销售占比</h3><div class="right"><span class="muted">今日</span></div></div>
          <div class="card-body" style="display:flex;gap:10px;align-items:center">
            ${donut(CATS)}
            <div style="flex:1">
              ${CATS.map(c => `<div class="legend" style="justify-content:space-between;margin:0 0 9px">
                <span><i style="background:${c.color}"></i>${c.name}</span><b>${c.value}%</b></div>`).join('')}
            </div>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-head"><h3>待办与预警</h3><div class="right"><span class="tag danger">5 项待处理</span></div></div>
          <div class="card-body flush">
            <div class="list">
              ${TODOS.map(t => `<div class="list-item">
                <div class="doticon" style="background:${t.bg};color:${t.fg}">${icon(t.ico, 15)}</div>
                <div class="li-main"><div class="li-t">${t.t}</div><div class="li-s">${t.s}</div></div>
                <span class="tag ${t.tag}">${t.v}</span>
              </div>`).join('')}
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h3>热销商品 TOP 5</h3><div class="right"><span class="muted">按销售额</span></div></div>
          <div class="card-body flush">
            <table class="tbl">
              <thead><tr><th>商品</th><th style="text-align:right">销量</th><th style="text-align:right">销售额</th><th style="width:110px">占比</th></tr></thead>
              <tbody>
                ${HOT.map(h => `<tr>
                  <td><div class="strong">${h.name}</div><div class="muted" style="font-size:11.5px">${h.sku}</div></td>
                  <td class="num">${h.sold}</td>
                  <td class="num strong">${h.amt}</td>
                  <td><div class="progress"><i style="width:${h.st}%"></i></div></td>
                </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>`);

  /* ---------- 页面：订单管理 ---------- */
  const orders = () => shell('orders', '交易管理 / 订单管理', `
    <div class="page">
      <div class="page-head">
        <div>
          <h1>订单管理</h1>
          <p>共 2,856 笔订单 · 今日新增 318 笔 · 数据每 1 分钟同步</p>
        </div>
        <div class="actions">
          <button class="btn">${icon('down', 15)} 导出</button>
          <button class="btn">${icon('print', 15)} 批量打印面单</button>
          <button class="btn primary">${icon('plus', 15)} 新建订单</button>
        </div>
      </div>

      <div class="kpi-grid" style="grid-template-columns:repeat(5,1fr);margin-bottom:14px">
        ${ORDER_STATS.map(s => `<div class="kpi" style="padding:12px 14px">
          <div class="k-label"><span class="tag ${s.c}" style="height:18px"><span class="dot"></span>${s.k}</span></div>
          <div class="k-value" style="font-size:21px;margin:6px 0 0">${s.v}</div>
        </div>`).join('')}
      </div>

      <div class="filters">
        <div class="field"><label>订单号 / 客户</label><div class="input"><span class="ph">输入订单号或客户名称</span></div></div>
        <div class="field"><label>订单状态</label><div class="input"><span>全部状态</span><span class="caret">▼</span></div></div>
        <div class="field"><label>支付方式</label><div class="input"><span>全部</span><span class="caret">▼</span></div></div>
        <div class="field"><label>所属门店</label><div class="input"><span>全部门店</span><span class="caret">▼</span></div></div>
        <div class="field"><label>下单时间</label><div class="input">${icon('cal', 14)}<span>11-18 ~ 11-24</span></div></div>
        <button class="btn primary">${icon('search', 15)} 查询</button>
        <button class="btn">重置</button>
        <div class="spacer"></div>
        <button class="btn ghost">${icon('filter', 15)} 更多筛选（3）</button>
      </div>

      <div class="table-wrap">
        <div class="toolbar">
          <span style="display:flex;align-items:center;gap:8px;font-size:13px">
            <span style="width:15px;height:15px;border:1.5px solid var(--border-strong);border-radius:4px;display:inline-block"></span>
            已选 <b>0</b> 项
          </span>
          <button class="btn sm" disabled style="opacity:.5">批量发货</button>
          <button class="btn sm" disabled style="opacity:.5">批量修改状态</button>
          <button class="btn sm" disabled style="opacity:.5">批量打印</button>
          <div class="right">
          <div class="seg"><span class="on">全部</span><span>待付款 46</span><span>待发货 42</span><span>配送中 128</span></div>
            <div class="icon-btn">${icon('refresh', 16)}</div>
            <div class="icon-btn">${icon('gear', 16)}</div>
          </div>
        </div>
        <table class="tbl">
          <thead>
            <tr>
              <th style="width:36px"><span style="width:15px;height:15px;border:1.5px solid var(--border-strong);border-radius:4px;display:inline-block"></span></th>
              <th>订单号 / 客户</th><th>门店</th><th>商品</th>
              <th style="text-align:right">金额</th><th>支付方式</th><th>状态</th><th>下单时间</th><th style="width:120px">操作</th>
            </tr>
          </thead>
          <tbody>
            ${ORDERS.map((o, i) => `<tr>
              <td><span style="width:15px;height:15px;border:1.5px solid var(--border-strong);border-radius:4px;display:inline-block"></span></td>
              <td>
                <div class="cell-user">
                  <div class="av" style="background:${AV[i % AV.length]}">${o.cust.slice(0, 1)}</div>
                  <div><div class="cu-n">${o.cust}</div><div class="cu-s mono">${o.no}</div></div>
                </div>
              </td>
              <td>${o.store}</td>
              <td style="max-width:260px"><div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${o.goods}</div></td>
              <td class="num strong">${o.amt}</td>
              <td>${o.pay}</td>
              <td><span class="tag ${o.stc}"><span class="dot"></span>${o.st}</span></td>
              <td class="muted">${o.time}</td>
              <td><span class="link">详情</span> <span class="muted">|</span> <span class="link">发货</span></td>
            </tr>`).join('')}
          </tbody>
        </table>
        <div class="pager">
          <span>共 2,856 条记录，每页 20 条</span>
          <div class="pages">
            <div class="pg">‹</div><div class="pg on">1</div><div class="pg">2</div><div class="pg">3</div>
            <div class="pg">…</div><div class="pg">143</div><div class="pg">›</div>
          </div>
        </div>
      </div>
    </div>`);

  const SKUS = [
    { spec: '550ml × 24桶 / 箱', price: '¥128.00', cost: '¥96.50', stock: '1,860', route: '320', safe: '400', st: 'normal' },
    { spec: '550ml × 12桶 / 箱', price: '¥68.00', cost: '¥51.20', stock: '640', route: '180', safe: '200', st: 'warn' },
    { spec: '1L × 12提 / 箱', price: '¥225.00', cost: '¥171.00', stock: '96', route: '240', safe: '120', st: 'danger' },
    { spec: '4L × 6桶 / 箱', price: '¥96.00', cost: '¥74.00', stock: '520', route: '60', safe: '150', st: 'normal' },
  ];

  const productDetail = () => shell('products', '商品管理 / 商品详情', `
    <div class="page">
      <div class="page-head">
        <div>
          <div class="crumb" style="margin-bottom:4px">商品管理 <span>/</span> 饮用水 <span>/</span> <b>农夫山泉天然水 550ml×24桶</b></div>
          <h1>农夫山泉天然水 550ml×24桶 <span class="tag success" style="margin-left:8px;vertical-align:middle"><span class="dot"></span>在售</span></h1>
          <p>SKU：WT-0021 · 类目：饮用水 / 桶装水 · 所属：云河优选（总仓）</p>
        </div>
        <div class="actions">
          <button class="btn">${icon('down', 15)} 导出</button>
          <button class="btn">${icon('chart', 15)} 销量明细</button>
          <button class="btn">下架</button>
          <button class="btn primary">编辑商品</button>
        </div>
      </div>

      <div class="grid-3" style="grid-template-columns: 1fr 320px; align-items:start">
        <div>
          <div class="card" style="margin-bottom:14px">
            <div class="card-head"><h3>规格与库存</h3><span class="sub">共 4 个规格组合</span>
              <div class="right"><button class="btn sm">批量改价</button><button class="btn sm">${icon('plus', 13)} 新增规格</button></div>
            </div>
            <div class="card-body flush">
              <table class="tbl">
                <thead><tr><th>规格组合</th><th style="text-align:right">售价</th><th style="text-align:right">成本</th>
                  <th style="text-align:right">可售库存</th><th style="text-align:right">在途</th><th style="text-align:right">安全水位</th><th>状态</th><th style="width:112px">操作</th></tr></thead>
                <tbody>
                  ${SKUS.map(s => `<tr>
                    <td class="strong">${s.spec}</td>
                    <td class="num">${s.price}</td>
                    <td class="num muted">${s.cost}</td>
                    <td class="num strong">${s.stock}</td>
                    <td class="num muted">${s.route}</td>
                    <td class="num muted">${s.safe}</td>
                    <td>${s.st === 'normal' ? '<span class="tag success"><span class="dot"></span>正常</span>'
                        : s.st === 'warn' ? '<span class="tag warning"><span class="dot"></span>偏低</span>'
                        : '<span class="tag danger"><span class="dot"></span>告警</span>'}</td>
                    <td style="white-space:nowrap"><span class="link">编辑</span> <span class="muted">|</span> <span class="link">补货</span></td>
                  </tr>`).join('')}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card" style="margin-bottom:14px">
            <div class="card-head"><h3>商品详情与卖点</h3><div class="right"><span class="muted">富文本 · 富文本编辑器</span></div></div>
            <div class="card-body">
              <div class="grid-2" style="margin-bottom:0;gap:16px">
                <div>
                  <div class="muted" style="font-size:12px;margin-bottom:6px">商品标题</div>
                  <div style="font-weight:600;margin-bottom:12px">农夫山泉天然水 550ml×24桶 整箱装 饮用纯净水</div>
                  <div class="muted" style="font-size:12px;margin-bottom:6px">卖点描述</div>
                  <div style="font-size:13px;color:var(--text-2);line-height:1.8">
                    源自千岛湖优质水源地，天然弱碱性饮用水；<br>
                    整箱配送更省心，门店自提 / 定时上门均可。
                  </div>
                </div>
                <div>
                  <div class="muted" style="font-size:12px;margin-bottom:6px">主图 / 详情图</div>
                  <div style="display:flex;gap:8px;flex-wrap:wrap">
                    ${['#dbeafe', '#e0f2fe', '#dcfce7', '#fef9c3', '#f3e8ff', '#ffe4e6'].map(bg =>
                      `<div style="width:74px;height:74px;border-radius:10px;background:${bg};border:1px solid var(--border)"></div>`).join('')}
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-head"><h3>变更记录</h3><div class="right"><span class="muted">近 30 天</span></div></div>
            <div class="card-body">
              <div class="timeline">
                <div class="tl-item"><span class="tl-dot"></span><div class="tl-body"><div class="tl-t">价格调整：550ml×24桶 由 ¥119.00 调整为 ¥128.00</div><div class="tl-s">李文静 · 2024-11-22 16:08 · 变更原因：经销商调价函</div></div></div>
                <div class="tl-item"><span class="tl-dot"></span><div class="tl-body"><div class="tl-t">库存盘点：+1,860 桶（华东仓）</div><div class="tl-s">王志强 · 2024-11-21 09:15 · 单据：PD-2024-1121-03</div></div></div>
                <div class="tl-item"><span class="tl-dot"></span><div class="tl-body"><div class="tl-t">详情图更新 3 张</div><div class="tl-s">张倩 · 2024-11-18 14:32</div></div></div>
              </div>
            </div>
          </div>
        </div>

        <div>
          <div class="card" style="margin-bottom:14px">
            <div class="card-head"><h3>发布状态</h3></div>
            <div class="card-body">
              <div class="row-between" style="margin-bottom:10px"><span class="muted">销售状态</span><span class="tag success"><span class="dot"></span>在售</span></div>
              <div class="row-between" style="margin-bottom:10px"><span class="muted">可见渠道</span><span>小程序 · H5 · 门店 POS</span></div>
              <div class="row-between" style="margin-bottom:10px"><span class="muted">品牌</span><span>农夫山泉</span></div>
              <div class="row-between" style="margin-bottom:10px"><span class="muted">供应商</span><span>农夫山泉经销商</span></div>
              <div class="row-between"><span class="muted">最后更新</span><span>2024-11-22 16:08</span></div>
              <div class="divider"></div>
              <button class="btn" style="width:100%;justify-content:center">${icon('warn', 15)} 申请调价 / 调库存</button>
            </div>
          </div>

          <div class="card" style="margin-bottom:14px">
            <div class="card-head"><h3>近 7 天表现</h3></div>
            <div class="card-body">
              <div class="row-between" style="margin-bottom:10px"><span class="muted">销量</span><b style="font-size:18px">1,286 桶</b></div>
              <div class="row-between" style="margin-bottom:10px"><span class="muted">销售额</span><b style="font-size:18px">¥77,160</b></div>
              <div class="row-between" style="margin-bottom:10px"><span class="muted">毛利率</span><span class="delta up">↑ 4.2%</span></div>
              <div class="row-between"><span class="muted">售罄率</span><span class="delta flat">持平</span></div>
            </div>
          </div>

          <div class="card">
            <div class="card-head"><h3>关联单据</h3></div>
            <div class="card-body flush">
              <div class="list">
                <div class="list-item"><div class="li-main"><div class="li-t">采购订单 PO-1187</div><div class="li-s">在途 320 桶</div></div><span class="tag info">运输中</span></div>
                <div class="list-item"><div class="li-main"><div class="li-t">库存调拨单 TR-0873</div><div class="li-s">至 3 家门店</div></div><span class="tag brand">待审核</span></div>
                <div class="list-item"><div class="li-main"><div class="li-t">售后单 AS-2211</div><div class="li-s">破损赔付 2 桶</div></div><span class="tag warning">处理中</span></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>`);

  const screens = { dashboard, orders, product: productDetail };

  document.addEventListener('DOMContentLoaded', () => {
    const el = document.getElementById('root');
    const key = document.body.dataset.screen || 'dashboard';
    el.innerHTML = screens[key] ? screens[key]() : '';
    document.body.style.background = getComputedStyle(document.body).getPropertyValue('--bg');
  });
})();
