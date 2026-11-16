import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Spin, message, Table, Tag, Select } from 'antd';
import { ArrowUpOutlined, ShopOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { useNavigate } from 'react-router-dom';
import { dashboardApi } from '../services/dashboardApi';
import { rbacApi } from '../services/rbacApi';
import { getPermissionKeys, setPermissionKeys, RBAC_MENU_CACHE } from '../utils/permissions';

const statusColors: Record<string, string> = { active: 'green', suspended: 'red', pending: 'orange', approved: 'green' };
const statusLabels: Record<string, string> = { active: '营业中', suspended: '已停业', pending: '待审核', approved: '已通过' };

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

      const [ov, ot, rt, mr, cat, city] = results.map(r => r.status === 'fulfilled' ? r.value?.data : null);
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

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  const orderChartOption = {
    title: { text: '订单趋势', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: orderTrend.map((r: any) => r.date) },
    yAxis: { type: 'value' },
    series: [{ name: '订单数', type: 'line', data: orderTrend.map((r: any) => r.order_count), smooth: true, areaStyle: { opacity: 0.2 } }],
    grid: { bottom: 30 },
  };

  const revenueChartOption = {
    title: { text: '抽佣趋势', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis', formatter: (p: any) => `${p[0].name}<br/>¥${p[0].value}` },
    xAxis: { type: 'category', data: revenueTrend.map((r: any) => r.date) },
    yAxis: { type: 'value' },
    series: [{ name: '抽佣收入', type: 'bar', data: revenueTrend.map((r: any) => Number(r.commission ?? r.revenue ?? 0)) }],
    grid: { bottom: 30 },
  };

  const categoryChartOption = {
    title: { text: '类目分布', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item' },
    series: [{
      type: 'pie', radius: '50%',
      data: categoryData.map((r: any) => ({
        name: r.category || r.category__name || r.category_name || '未分类',
        value: r.total ?? r.count ?? r.total_sales ?? 0,
      })),
    }],
  };

  const cityChartOption = {
    title: { text: '城市分布', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item' },
    series: [{
      type: 'pie', radius: ['40%', '70%'],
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
    { title: '订单数', dataIndex: 'order_count', key: 'order_count', width: 80 },
    { title: 'GMV', dataIndex: 'gmv', key: 'gmv', width: 100, render: (v: string) => `¥${v}` },
    { title: '评分', dataIndex: 'avg_rating', key: 'avg_rating', width: 70, render: (v: string) => v ? Number(v).toFixed(1) : '-' },
    { title: '状态', dataIndex: 'status', key: 'status', width: 80, render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v]}</Tag> },
  ];

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>平台数据看板</h2>
        <Select
          value={timeRange}
          style={{ width: 140 }}
          onChange={(v) => setTimeRange(v)}
          options={[
            { value: 'all', label: '全部时间' },
            { value: 'last_90_days', label: '近 90 天' },
            { value: 'last_30_days', label: '近 30 天' },
            { value: 'last_7_days', label: '近 7 天' },
          ]}
        />
      </div>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card>
            <Statistic title="GMV" value={overview?.gmv || 0} precision={2} prefix="¥" />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="订单数" value={overview?.total_orders || 0} suffix="笔" />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="商户数" value={overview?.total_merchants || 0} suffix="家" prefix={<ShopOutlined />} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="抽佣收入" value={overview?.platform_commission ?? overview?.total_commission ?? 0} precision={2} prefix="¥" suffix={<ArrowUpOutlined style={{ fontSize: 16 }} />} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card>
            <Statistic title="退款金额" value={overview?.total_refunds || 0} precision={2} prefix="¥" valueStyle={{ color: '#ff4d4f' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="平均评分" value={overview?.avg_rating || 0} precision={1} suffix="/ 5" valueStyle={{ color: '#faad14' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="用户数" value={overview?.total_users || 0} prefix={<ShopOutlined />} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="评价数" value={overview?.total_reviews || 0} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={12}>
          <Card><ReactECharts option={orderChartOption} style={{ height: 300 }} /></Card>
        </Col>
        <Col span={12}>
          <Card><ReactECharts option={revenueChartOption} style={{ height: 300 }} /></Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={12}>
          <Card><ReactECharts option={categoryChartOption} style={{ height: 300 }} /></Card>
        </Col>
        <Col span={12}>
          <Card><ReactECharts option={cityChartOption} style={{ height: 300 }} /></Card>
        </Col>
      </Row>

      <Card title="商户排名 TOP 10">
        <Table columns={rankingColumns} dataSource={merchantRanking.slice(0, 10)} rowKey="id" pagination={false} size="small" />
      </Card>
    </div>
  );
};

export default Dashboard;
