import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Spin, message, Select, Button } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import ReactECharts from 'echarts-for-react';
import { dashboardApi } from '../../services/dashboardApi';

const MerchantOverview: React.FC = () => {
  const navigate = useNavigate();
  const { merchantId } = useParams<{ merchantId: string }>();
  const mid = Number(merchantId);
  const [overview, setOverview] = useState<any>(null);
  const [orderTrend, setOrderTrend] = useState<any[]>([]);
  const [revenueTrend, setRevenueTrend] = useState<any[]>([]);
  const [ratingTrend, setRatingTrend] = useState<any[]>([]);
  const [responseRate, setResponseRate] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [period, setPeriod] = useState('7d');

  useEffect(() => { if (mid) fetchAll(); }, [mid, period]);

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [ov, ot, rt, rat, rr] = await Promise.all([
        dashboardApi.merchantOverview(mid, { period }).catch(() => null),
        dashboardApi.merchantOrderTrend(mid, { period }).catch(() => []),
        dashboardApi.merchantRevenueTrend(mid, { period }).catch(() => []),
        dashboardApi.merchantRatingTrend(mid, { period }).catch(() => []),
        dashboardApi.merchantReviewResponseRate(mid).catch(() => null),
      ]);
      setOverview(ov?.data ?? ov);
      setOrderTrend(Array.isArray(ot?.data) ? ot.data : Array.isArray(ot?.data?.results) ? ot.data.results : Array.isArray(ot) ? ot : []);
      setRevenueTrend(Array.isArray(rt?.data) ? rt.data : Array.isArray(rt?.data?.results) ? rt.data.results : Array.isArray(rt) ? rt : []);
      setRatingTrend(Array.isArray(rat?.data) ? rat.data : Array.isArray(rat?.data?.results) ? rat.data.results : Array.isArray(rat) ? rat : []);
      setResponseRate(rr?.data ?? rr);
    } catch {
      message.error('获取商户看板数据失败');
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
    series: [
      { name: '订单数', type: 'line', data: orderTrend.map((r: any) => r.order_count), smooth: true },
      { name: '已完成', type: 'line', data: orderTrend.map((r: any) => r.completed_count || 0), smooth: true, lineStyle: { type: 'dashed' } },
    ],
    grid: { bottom: 30 },
  };

  const revenueChartOption = {
    title: { text: '收入趋势', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis', formatter: (p: any) => `${p[0].name}<br/>¥${p[0].value}` },
    xAxis: { type: 'category', data: revenueTrend.map((r: any) => r.date) },
    yAxis: { type: 'value' },
    series: [{ name: '收入', type: 'bar', data: revenueTrend.map((r: any) => Number(r.revenue)) }],
    grid: { bottom: 30 },
  };

  const ratingChartOption = {
    title: { text: '评分趋势', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: ratingTrend.map((r: any) => r.date) },
    yAxis: { type: 'value', min: 0, max: 5 },
    series: [{ name: '平均评分', type: 'line', data: ratingTrend.map((r: any) => Number(r.avg_rating)), smooth: true, lineStyle: { color: '#faad14' } }],
    grid: { bottom: 30 },
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/merchants')}>返回商户列表</Button>
        <Select value={period} onChange={setPeriod} style={{ width: 120 }}>
          <Select.Option value="7d">近7天</Select.Option>
          <Select.Option value="30d">近30天</Select.Option>
          <Select.Option value="90d">近90天</Select.Option>
        </Select>
      </div>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card>
            <Statistic title="总销售额" value={overview?.total_revenue || 0} precision={2} prefix="¥" />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="订单数" value={overview?.total_orders || 0} suffix="笔" />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="平均评分" value={overview?.avg_rating || 0} precision={1} suffix="/ 5" valueStyle={{ color: '#faad14' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="评价数" value={overview?.total_reviews || 0} />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Card>
            <Statistic title="待处理订单" value={overview?.pending_orders || 0} valueStyle={{ color: '#fa8c16' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="退款金额" value={overview?.refund_amount || 0} precision={2} prefix="¥" valueStyle={{ color: '#ff4d4f' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="回复率" value={responseRate?.response_rate ? Number(responseRate.response_rate) * 100 : 0} precision={1} suffix="%" />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="收藏数" value={overview?.favorite_count || 0} />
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

      <Row gutter={[16, 16]}>
        <Col span={12}>
          <Card><ReactECharts option={ratingChartOption} style={{ height: 300 }} /></Card>
        </Col>
      </Row>
    </div>
  );
};

export default MerchantOverview;
