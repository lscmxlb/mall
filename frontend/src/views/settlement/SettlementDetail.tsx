import React, { useState, useEffect } from 'react';
import { Descriptions, Card, Button, Space, Tag, Spin, message } from 'antd';
import { ArrowLeftOutlined, CheckOutlined, DollarOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { settlementApi } from '../../services/settlementApi';

const statusColors: Record<string, string> = { pending: 'orange', confirmed: 'blue', paid: 'green', disputed: 'red' };
const statusLabels: Record<string, string> = { pending: '待确认', confirmed: '已确认', paid: '已打款', disputed: '有争议' };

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
    } catch { message.error('确认失败'); }
  };

  const handlePay = async () => {
    if (!data) return;
    try {
      await settlementApi.paySettlement(data.id);
      message.success('已标记打款');
      fetchData(data.id);
    } catch { message.error('打款标记失败'); }
  };

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  if (!data) return <div style={{ padding: 24 }}>结算单不存在</div>;

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/settlement')}>返回列表</Button>
          {data.status === 'pending' && <Button type="primary" icon={<CheckOutlined />} onClick={handleConfirm}>确认</Button>}
          {data.status === 'confirmed' && <Button type="primary" icon={<DollarOutlined />} onClick={handlePay}>标记打款</Button>}
        </Space>
      </div>
      <Card title={`结算单 #${data.id}`} extra={<Tag color={statusColors[data.status]}>{statusLabels[data.status]}</Tag>}>
        <Descriptions bordered column={2}>
          <Descriptions.Item label="商户">{data.merchant_name}</Descriptions.Item>
          <Descriptions.Item label="结算周期">{data.period_start} ~ {data.period_end}</Descriptions.Item>
          <Descriptions.Item label="总销售额">¥{data.total_sales}</Descriptions.Item>
          <Descriptions.Item label="平台抽佣">¥{data.platform_commission}</Descriptions.Item>
          <Descriptions.Item label="退款金额">¥{data.refund_amount}</Descriptions.Item>
          <Descriptions.Item label="结算金额" labelStyle={{ color: '#52c41a' }}><strong style={{ color: '#52c41a' }}>¥{data.settlement_amount}</strong></Descriptions.Item>
          <Descriptions.Item label="创建时间">{data.created_at}</Descriptions.Item>
          <Descriptions.Item label="确认时间">{data.confirmed_at || '-'}</Descriptions.Item>
          <Descriptions.Item label="打款时间">{data.paid_at || '-'}</Descriptions.Item>
        </Descriptions>
      </Card>
    </div>
  );
};

export default SettlementDetail;
