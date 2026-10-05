import React, { useState, useEffect } from 'react';
import { Descriptions, Card, Button, Space, Tag, Spin, message, Table } from 'antd';
import { ArrowLeftOutlined, CheckOutlined, DollarOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { settlementApi } from '../../services/settlementApi';

const statusColors: Record<string, string> = { pending: 'orange', confirmed: 'blue', paid: 'green' };
const statusLabels: Record<string, string> = { pending: '待确认', confirmed: '已确认', paid: '已打款' };
const typeColors: Record<string, string> = { sale: 'green', refund: 'red' };
const typeLabels: Record<string, string> = { sale: '销售', refund: '退款冲销' };

const signedMoney = (v: string) => (
  <span style={{ color: Number(v) >= 0 ? '#52c41a' : '#ff4d4f' }}>¥{v}</span>
);

const SettlementDetail: React.FC = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (id) fetchData(Number(id));
  }, [id]);

  const fetchData = async (setId: number) => {
    setLoading(true);
    try {
      const res = await settlementApi.settlementDetail(setId);
      setData(res?.data ?? res);
    } catch {
      message.error('获取结算单详情失败');
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async () => {
    if (!data) return;
    try {
      await settlementApi.confirmSettlement(data.id);
      message.success('已确认');
      fetchData(data.id);
    } catch (e: any) { message.error(e?.message || '确认失败'); }
  };

  const handlePay = async () => {
    if (!data) return;
    try {
      await settlementApi.paySettlement(data.id);
      message.success('已标记打款');
      fetchData(data.id);
    } catch (e: any) { message.error(e?.message || '打款标记失败'); }
  };

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  if (!data) return <div style={{ padding: 24 }}>结算单不存在</div>;

  const entryColumns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '类型', dataIndex: 'type', key: 'type', render: (v: string) => <Tag color={typeColors[v]}>{typeLabels[v] || v}</Tag> },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: signedMoney },
    { title: '平台佣金', dataIndex: 'commission', key: 'commission', render: signedMoney },
    { title: '费率快照', dataIndex: 'rate_snapshot', key: 'rate_snapshot', render: (v: string) => `${(Number(v) * 100).toFixed(2)}%` },
    { title: '说明', dataIndex: 'description', key: 'description', ellipsis: true },
    { title: '记账时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/settlement')}>返回列表</Button>
          {data.status === 'pending' && <Button type="primary" icon={<CheckOutlined />} onClick={handleConfirm}>确认</Button>}
          {data.status === 'confirmed' && <Button type="primary" icon={<DollarOutlined />} onClick={handlePay}>标记打款</Button>}
        </Space>
      </div>
      <Card title={`结算单 ${data.number}`} extra={<Tag color={statusColors[data.status]}>{statusLabels[data.status] || data.status}</Tag>}
        style={{ marginBottom: 16 }}>
        <Descriptions bordered column={2}>
          <Descriptions.Item label="商户">{data.merchant_name}</Descriptions.Item>
          <Descriptions.Item label="结算周期">{data.period_start} ~ {data.period_end}</Descriptions.Item>
          <Descriptions.Item label="总销售额">¥{data.total_sales}</Descriptions.Item>
          <Descriptions.Item label="平台抽佣（净额）">¥{data.platform_commission}</Descriptions.Item>
          <Descriptions.Item label="退款金额">¥{data.refund_amount}</Descriptions.Item>
          <Descriptions.Item label="结算金额" labelStyle={{ color: '#52c41a' }}><strong style={{ color: Number(data.settlement_amount) >= 0 ? '#52c41a' : '#ff4d4f' }}>¥{data.settlement_amount}</strong></Descriptions.Item>
          <Descriptions.Item label="创建人">{data.created_by_name || '-'}</Descriptions.Item>
          <Descriptions.Item label="创建时间">{data.created_at}</Descriptions.Item>
          <Descriptions.Item label="确认时间">{data.confirmed_at || '-'}</Descriptions.Item>
          <Descriptions.Item label="打款时间">{data.paid_at || '-'}</Descriptions.Item>
          <Descriptions.Item label="备注" span={2}>{data.notes || '-'}</Descriptions.Item>
        </Descriptions>
      </Card>
      <Card title={`台账明细（${data.entries?.length ?? 0} 条）`}>
        <Table columns={entryColumns} dataSource={data.entries || []} rowKey="id" pagination={false} size="small" />
      </Card>
    </div>
  );
};

export default SettlementDetail;
