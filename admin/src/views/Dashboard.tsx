import React, { useState, useEffect } from 'react';
import { Button, Spin, message, Table, Tag, Segmented, Empty } from 'antd';
import { ReloadOutlined, DownloadOutlined, ShopOutlined, RiseOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { useNavigate } from 'react-router-dom';
import { dashboardApi } from '../services/dashboardApi';
import { rbacApi } from '../services/rbacApi';
import { getPermissionKeys, setPermissionKeys, RBAC_MENU_CACHE } from '../utils/permissions';

const BRAND = '#2563eb';
const PALETTE = ['#2563eb', '#10b981', '#f59e0b', '#8b5cf6', '#0ea5e9', '#ef4444', '#14b8a6'];

const statusColors: Record<string, string> = { active: 'green', suspended: 'red', pending: 'orange', approved: 'green' };
const statusLabels: Record<string, string> = { active: '营业中', suspended: '已停业', pending: '待审核', approved: '已通过' };

const money = (value: any) => `¥${Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

// 入驻商主理人（仅 merchant:* 权限键）不具备平台看板权限，重定向到其工作台
const isMerchantOnly = async (): Promise<boolean> => {
  let keys = getPermissionKeys();
  if (keys === null) {
    try {
      const payload = await rbacApi.fetchMyMenuTree();
      setPermissionKeys(payload.permission_keys || []);
      localStorage.setItem(RBAC_MENU_CACHE, JSON.stringify(payload));
      keys = payload.permission_keys || [];
    } catch {
      return false;
    }
  }
  return keys.length > 0 && keys.every((k) => k.startsWith('merchant:'));
};

const Dashboard: React.FC = () => {
  const navigate = useNavigate();
  const [overview, setOverview] = useState<any>(null);
  const [orderTrend, setOrderTrend] = useState<any[]>([]);
  const [revenueTrend, setRevenueTrend] = useState<any[]>([]);
  const [merchantRanking, setMerchantRanking] = useState<any[]>([]);
  const [categoryData, setCategoryData] = useState<any[]>([]);
  const [cityData, setCityData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  // 时间窗：默认「全部」，避免历史/种子数据落在近 7 天窗外导致看板首屏零数据
  const [timeRange, setTimeRange] = useState('all');

  useEffect(() => { fetchAll(); }, [timeRange]);

  const fetchAll = async () => {
    setLoading(true);
    try {
      if (await isMerchantOnly()) {
        navigate('/merchant/products', { replace: true });
        return;
      }
      const range = { time_range: timeRange };
      const results = await Promise.allSettled([
        dashboardApi.platformOverview(range),
        dashboardApi.platformOrderTrend(range),
        dashboardApi.platformRevenueTrend(range),
        dashboardApi.platformMerchantRanking(range),
        dashboardApi.platformCategoryDistribution(range),
        dashboardApi.platformCityDistribution(range),
      ]);

      // Check if any request failed with Unauthorized
      const anyUnauthorized = results.some(r => r.status === 'rejected' && (r as PromiseRejectedResult).reason?.message === 'Unauthorized');
      if (anyUnauthorized) {
        navigate('/login', { replace: true });
        return;
      }

      const [ov, ot, rt, mr, cat, city] = results.map(r => r.status === 'fulfilled' ? (r.value as any)?.data : null);
      // 后端契约（P4-5 重建后）：overview 平铺 KPI，趋势取 .trend，排名取 .ranking，分布取 .distribution
      setOverview(ov);
      setOrderTrend(Array.isArray(ot?.trend) ? ot.trend : Array.isArray(ot?.results) ? ot.results : []);
      setRevenueTrend(Array.isArray(rt?.trend) ? rt.trend : Array.isArray(rt?.results) ? rt.results : []);
      setMerchantRanking(Array.isArray(mr?.ranking) ? mr.ranking : Array.isArray(mr?.results) ? mr.results : []);
      setCategoryData(Array.isArray(cat?.distribution) ? cat.distribution : Array.isArray(cat?.results) ? cat.results : []);
      setCityData(Array.isArray(city?.distribution) ? city.distribution : Array.isArray(city?.results) ? city.results : []);
    } catch {
      message.error('获取看板数据失败');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '120px auto' }} />;

  const baseAxis = {
    axisLine: { lineStyle: { color: '#e6eaf0' } },
    axisLabel: { color: '#94a3b8', fontSize: 11 },
    splitLine: { lineStyle: { color: '#eef1f6' } },
  };

  const orderChartOption = {
    grid: { left: 8, right: 16, top: 24, bottom: 8, containLabel: true },
    tooltip: { trigger: 'axis', backgroundColor: '#0f172a', borderWidth: 0, textStyle: { color: '#fff', fontSize: 12 } },
    xAxis: { type: 'category', data: orderTrend.map((r: any) => r.date), ...baseAxis, splitLine: { show: false } },
    yAxis: { type: 'value', ...baseAxis },
    series: [{
      name: '订单数', type: 'line', smooth: true, data: orderTrend.map((r: any) => r.order_count),
      symbol: 'none',
      lineStyle: { width: 2.4, color: BRAND },
      itemStyle: { color: BRAND },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [{ offset: 0, color: 'rgba(37,99,235,0.24)' }, { offset: 1, color: 'rgba(37,99,235,0)' }],
        },
      },
    }],
  };

  const revenueChartOption = {
    grid: { left: 8, right: 16, top: 24, bottom: 8, containLabel: true },
    tooltip: { trigger: 'axis', backgroundColor: '#0f172a', borderWidth: 0, textStyle: { color: '#fff', fontSize: 12 } },
    xAxis: { type: 'category', data: revenueTrend.map((r: any) => r.date), ...baseAxis, splitLine: { show: false } },
    yAxis: { type: 'value', ...baseAxis, axisLabel: { color: '#94a3b8', fontSize: 11, formatter: (v: number) => `¥${v}` } },
    series: [{
      name: '抽佣收入', type: 'bar', barMaxWidth: 22,
      data: revenueTrend.map((r: any) => Number(r.commission ?? r.revenue ?? 0)),
      itemStyle: { color: BRAND, borderRadius: [4, 4, 0, 0] },
    }],
  };

  const categoryChartOption = {
    tooltip: { trigger: 'item', backgroundColor: '#0f172a', borderWidth: 0, textStyle: { color: '#fff', fontSize: 12 } },
    legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { color: '#475569', fontSize: 12 } },
    color: PALETTE,
    series: [{
      name: '类目分布', type: 'pie', radius: ['46%', '68%'], center: ['50%', '44%'],
      avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 2, borderRadius: 4 },
      label: { show: false },
      data: categoryData.map((r: any) => ({
        name: r.category || r.category__name || r.category_name || '未分类',
        value: r.total ?? r.count ?? r.total_sales ?? 0,
      })),
    }],
  };

  const cityChartOption = {
    tooltip: { trigger: 'item', backgroundColor: '#0f172a', borderWidth: 0, textStyle: { color: '#fff', fontSize: 12 } },
    legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { color: '#475569', fontSize: 12 } },
    color: PALETTE,
    series: [{
      name: '城市分布', type: 'pie', radius: ['46%', '68%'], center: ['50%', '44%'],
      avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 2, borderRadius: 4 },
      label: { show: false },
      data: cityData.map((r: any) => ({
        name: r.city || r.mall__city || '未填写',
        value: r.total ?? r.count ?? r.total_sales ?? 0,
      })),
    }],
  };

  const rankingColumns = [
    { title: '排名', key: 'rank', width: 60, render: (_: any, __: any, i: number) => i + 1 },
    // BUG-012：/api/data-visualization/dashboard/platform/merchant-ranking/ 返回的是
    // `name`（见 views_dashboard.py），而这里按 `merchant_name` 取 → 订单数/GMV 有值、
    // 商户名整列空白。两个键都兜，避免后端换名再踩一次。
    { title: '商户', key: 'merchant_name', render: (_: any, r: any) => r.merchant_name || r.name || '-' },
    { title: '订单数', dataIndex: 'order_count', key: 'order_count', width: 90, align: 'right' as const },
    { title: 'GMV', dataIndex: 'gmv', key: 'gmv', width: 130, align: 'right' as const, render: (v: string) => money(v) },
    { title: '评分', dataIndex: 'avg_rating', key: 'avg_rating', width: 80, align: 'right' as const, render: (v: string) => (v ? Number(v).toFixed(1) : '-') },
    { title: '状态', key: 'status', width: 100, render: (_: any, r: any) => <Tag color={statusColors[r.status]}>{statusLabels[r.status] || r.status}</Tag> },
  ];

  const kpis = [
    { label: 'GMV', value: money(overview?.gmv || 0), foot: '平台累计成交额', icon: <RiseOutlined /> },
    { label: '订单数', value: `${overview?.total_orders || 0}`, foot: '累计成交笔数', unit: '笔' },
    { label: '商户数', value: `${overview?.total_merchants || 0}`, foot: '已入驻商户', unit: '家', icon: <ShopOutlined /> },
    { label: '抽佣收入', value: money(overview?.platform_commission ?? overview?.total_commission ?? 0), foot: '平台服务收入' },
  ];

  const secondary = [
    { label: '退款金额', value: money(overview?.total_refunds || 0), foot: '累计退款', color: 'var(--danger)' },
    { label: '平均评分', value: `${Number(overview?.avg_rating || 0).toFixed(1)}`, foot: '满分 5.0', color: 'var(--warning)' },
    { label: '用户数', value: `${overview?.total_users || 0}`, foot: '注册用户' },
    { label: '评价数', value: `${overview?.total_reviews || 0}`, foot: '累计评价' },
  ];

  const panel = (title: string, sub: string, right: React.ReactNode, body: React.ReactNode, flush = false) => (
    <div className="panel">
      <div className="panel-head">
        <h3>{title}</h3>
        <span className="panel-sub">{sub}</span>
        {right ? <div className="panel-right">{right}</div> : null}
      </div>
      <div className={flush ? 'panel-body flush' : 'panel-body'}>{body}</div>
    </div>
  );

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>平台经营看板</h1>
          <p className="page-desc">汇总商品、订单、商户与抽佣数据，用于日常经营决策</p>
        </div>
        <div className="page-actions">
          <Segmented
            value={timeRange}
            onChange={(value) => setTimeRange(value as string)}
            options={[
              { label: '全部时间', value: 'all' },
              { label: '近 90 天', value: 'last_90_days' },
              { label: '近 30 天', value: 'last_30_days' },
              { label: '近 7 天', value: 'last_7_days' },
            ]}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchAll}>刷新</Button>
          <Button icon={<DownloadOutlined />}>导出报表</Button>
        </div>
      </div>

      <div className="kpi-grid">
        {kpis.map((kpi) => (
          <div className="kpi-card" key={kpi.label}>
            <div className="k-label">{kpi.icon ? <span style={{ color: 'var(--brand)' }}>{kpi.icon}</span> : null}{kpi.label}</div>
            <div className="k-value">
              {kpi.value}{kpi.unit ? <small>{kpi.unit}</small> : null}
            </div>
            <div className="k-foot"><span>{kpi.foot}</span></div>
          </div>
        ))}
      </div>

      <div className="stat-strip">
        {secondary.map((item) => (
          <div className="stat-chip" key={item.label}>
            <div className="s-label">{item.label}</div>
            <div className="s-value" style={item.color ? { color: item.color } : undefined}>{item.value}</div>
            <div className="s-foot">{item.foot}</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.35fr 1fr', gap: 14, marginBottom: 14 }}>
        {panel('订单趋势', '按日统计成交笔数', null, orderTrend.length
          ? <ReactECharts option={orderChartOption} style={{ height: 300 }} />
          : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无订单数据" />)}
        {panel('类目销售分布', '各一级类目成交占比', null, categoryData.length
          ? <ReactECharts option={categoryChartOption} style={{ height: 300 }} />
          : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无类目数据" />)}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 14 }}>
        {panel('抽佣收入趋势', '平台服务收入按日统计', null, revenueTrend.length
          ? <ReactECharts option={revenueChartOption} style={{ height: 280 }} />
          : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无抽佣数据" />)}
        {panel('城市分布', '成交订单所在城市', null, cityData.length
          ? <ReactECharts option={cityChartOption} style={{ height: 280 }} />
          : <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无城市数据" />)}
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>商户排名 TOP 10</h3>
          <span className="panel-sub">按 GMV 排序</span>
        </div>
        <div className="panel-body flush">
          <Table
            columns={rankingColumns}
            dataSource={merchantRanking.slice(0, 10)}
            rowKey={(row: any) => row.id ?? row.merchant_name ?? row.name}
            pagination={false}
            size="middle"
          />
        </div>
      </div>
    </div>
  );
};

export default Dashboard;
