import React, { useState, useEffect } from 'react';
import { Descriptions, Card, Button, Space, Tag, Image, Spin, message, Divider } from 'antd';
import { ArrowLeftOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';

const statusLabels: Record<string, string> = { pending: '待审核', approved: '已通过', suspended: '已暂停', rejected: '已拒绝' };
const statusColors: Record<string, string> = { pending: 'orange', approved: 'green', suspended: 'red', rejected: 'default' };

const MerchantDetail: React.FC = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [merchant, setMerchant] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (id) fetchMerchant(Number(id));
  }, [id]);

  const fetchMerchant = async (merchantId: number) => {
    setLoading(true);
    try {
      const res = await merchantApi.detail(merchantId);
      setMerchant(res?.data ?? res);
    } catch {
      message.error('获取商户详情失败');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  if (!merchant) return <div style={{ padding: 24 }}>商户不存在</div>;

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space>
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/merchants')}>返回列表</Button>
          <Button type="primary" icon={<EditOutlined />} onClick={() => navigate(`/merchants/${merchant.id}/edit`)}>编辑</Button>
        </Space>
      </div>
      <Card title={merchant.name} extra={<Tag color={statusColors[merchant.status]}>{statusLabels[merchant.status]}</Tag>}>
        <Descriptions bordered column={2}>
          <Descriptions.Item label="ID">{merchant.id}</Descriptions.Item>
          <Descriptions.Item label="Slug">{merchant.slug}</Descriptions.Item>
          <Descriptions.Item label="联系电话">{merchant.phone || '-'}</Descriptions.Item>
          <Descriptions.Item label="类目">{merchant.category_name || '-'}</Descriptions.Item>
          <Descriptions.Item label="城市">{merchant.city || '-'}</Descriptions.Item>
          <Descriptions.Item label="区县">{merchant.district || '-'}</Descriptions.Item>
          <Descriptions.Item label="地址">{merchant.address || '-'}</Descriptions.Item>
          <Descriptions.Item label="服务半径">{merchant.service_radius ? `${merchant.service_radius}km` : '-'}</Descriptions.Item>
          <Descriptions.Item label="评分">{merchant.rating} ★</Descriptions.Item>
          <Descriptions.Item label="评价数">{merchant.review_count}</Descriptions.Item>
          <Descriptions.Item label="订单数">{merchant.order_count}</Descriptions.Item>
          <Descriptions.Item label="抽佣比例">{merchant.commission_rate ? `${(Number(merchant.commission_rate) * 100).toFixed(1)}%` : '-'}</Descriptions.Item>
          <Descriptions.Item label="是否支持配送">{merchant.is_delivery ? '是' : '否'}</Descriptions.Item>
          <Descriptions.Item label="配送费">{merchant.delivery_fee ? `¥${merchant.delivery_fee}` : '-'}</Descriptions.Item>
          <Descriptions.Item label="起送金额">{merchant.min_order_amount ? `¥${merchant.min_order_amount}` : '-'}</Descriptions.Item>
          <Descriptions.Item label="营业时间">{merchant.business_hours ? JSON.stringify(merchant.business_hours) : '-'}</Descriptions.Item>
        </Descriptions>
        {merchant.description && (
          <>
            <Divider />
            <h4>简介</h4>
            <p>{merchant.description}</p>
          </>
        )}
      </Card>
    </div>
  );
};

export default MerchantDetail;
