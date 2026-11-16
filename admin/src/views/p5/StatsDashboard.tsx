import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Table, Statistic, Select, DatePicker } from 'antd';
import { TrophyOutlined, CreditCardOutlined, UserAddOutlined, RiseOutlined } from '@ant-design/icons';
import { statsApi } from '../../services/api';

const { RangePicker } = DatePicker;

const StatsDashboard: React.FC = () => {
  const [topProducts, setTopProducts] = useState<any[]>([]);
  const [paymentDist, setPaymentDist] = useState<any[]>([]);
  const [userTrend, setUserTrend] = useState<any[]>([]);
  const [days, setDays] = useState(30);
  const [loading, setLoading] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [p, d, u] = await Promise.all([
        statsApi.getTopProducts({ limit: 10, days }),
        statsApi.getPaymentDistribution({ days }),
        statsApi.getUserTrend({ days }),
      ]);
      setTopProducts(p.data?.results || []);
      setPaymentDist(d.data?.results || []);
      setUserTrend(u.data?.results || []);
    } catch { /* silent */ }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, [days]);

  const productColumns = [
    { title: '排名', key: 'rank', width: 60, render: (_: any, __: any, i: number) => i + 1 },
    { title: '商品名称', dataIndex: 'product_name', key: 'product_name', ellipsis: true },
    { title: '销量', dataIndex: 'total_quantity', key: 'total_quantity', width: 100 },
    { title: '订单数', dataIndex: 'total_orders', key: 'total_orders', width: 100 },
    { title: '销售额', dataIndex: 'total_revenue', key: 'total_revenue', width: 120, render: (v: string) => `¥${v}` },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2><RiseOutlined /> 数据统计</h2>
        <Select value={days} onChange={setDays} style={{ width: 120 }}>
          <Select.Option value={7}>近7天</Select.Option>
          <Select.Option value={30}>近30天</Select.Option>
          <Select.Option value={90}>近90天</Select.Option>
        </Select>
      </div>
      <Row gutter={[16, 16]}>
        <Col span={24}>
          <Card title={<><TrophyOutlined /> 热销商品 Top 10</>} loading={loading}>
            <Table columns={productColumns} dataSource={topProducts} rowKey="product_id" size="small" pagination={false} />
          </Card>
        </Col>
        <Col span={12}>
          <Card title={<><CreditCardOutlined /> 支付方式分布</>} loading={loading}>
            <Table dataSource={paymentDist} rowKey="method" size="small" pagination={false}>
              <Table.Column title="支付方式" dataIndex="method_name" />
              <Table.Column title="笔数" dataIndex="count" />
              <Table.Column title="金额" dataIndex="total_amount" render={(v: string) => `¥${v}`} />
            </Table>
          </Card>
        </Col>
        <Col span={12}>
          <Card title={<><UserAddOutlined /> 新增用户趋势</>} loading={loading}>
            <Table dataSource={userTrend} rowKey="date" size="small" pagination={{ pageSize: 7 }}>
              <Table.Column title="日期" dataIndex="date" />
              <Table.Column title="新增用户" dataIndex="count" />
            </Table>
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default StatsDashboard;
