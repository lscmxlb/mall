import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, Input, Select, Avatar } from 'antd';
import { DeleteOutlined, EyeOutlined, CheckCircleOutlined, StopOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { reviewApi } from '../../services/reviewApi';

const statusColors: Record<string, string> = { published: 'green', hidden: 'default', pending_review: 'orange' };
const statusLabels: Record<string, string> = { published: '已发布', hidden: '已隐藏', pending_review: '待审核' };

const ReviewList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ merchant: '', rating: '', status: '' });

  const fetchData = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (filters.merchant) params.merchant = filters.merchant;
      if (filters.rating) params.rating = filters.rating;
      if (filters.status) params.status = filters.status;
      const res = await reviewApi.list(params);
      setData(res?.data?.results ?? res?.results ?? res?.data ?? []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch {
      message.error('获取评价列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleDelete = async (id: number) => {
    try {
      await reviewApi.delete(id);
      message.success('已删除');
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('删除失败');
    }
  };

  const handleModerate = async (id: number, status: string) => {
    try {
      await reviewApi.moderate(id, status);
      message.success(status === 'published' ? '已通过并展示' : status === 'hidden' ? '已隐藏' : '已退回待审');
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('审核操作失败');
    }
  };

  const renderStars = (rating: number) => '★'.repeat(rating) + '☆'.repeat(5 - rating);

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '用户', dataIndex: 'user_name', key: 'user_name' },
    { title: '商户', dataIndex: 'merchant_name', key: 'merchant_name' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '评分', dataIndex: 'rating', key: 'rating', render: (v: number) => <span style={{ color: '#faad14' }}>{renderStars(v)}</span> },
    { title: '内容', dataIndex: 'content', key: 'content', ellipsis: true },
    { title: '点赞', dataIndex: 'like_count', key: 'like_count', width: 70 },
    { title: '回复', dataIndex: 'merchant_reply', key: 'merchant_reply', render: (v: string) => v ? <Tag color="blue">已回复</Tag> : '未回复' },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v]}</Tag> },
    { title: '时间', dataIndex: 'created_at', key: 'created_at', width: 160 },
    {
      title: '操作',
      key: 'action',
      render: (_: any, r: any) => (
        <Space>
          {r.status !== 'published' && (
            <Button type="link" size="small" icon={<CheckCircleOutlined />} onClick={() => handleModerate(r.id, 'published')}>通过</Button>
          )}
          {r.status !== 'hidden' && (
            <Button type="link" size="small" icon={<StopOutlined />} onClick={() => handleModerate(r.id, 'hidden')}>隐藏</Button>
          )}
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => navigate(`/reviews/${r.id}`)}>详情</Button>
          <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
            <Button type="link" size="small" icon={<DeleteOutlined />} danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', gap: 16, marginBottom: 16 }}>
        <Input placeholder="商户ID筛选" style={{ width: 150 }} value={filters.merchant} onChange={e => setFilters({ ...filters, merchant: e.target.value })} onPressEnter={() => fetchData(1, pagination.pageSize)} />
        <Select style={{ width: 120 }} placeholder="评分" allowClear value={filters.rating} onChange={v => { setFilters({ ...filters, rating: v || '' }); fetchData(1, pagination.pageSize); }}>
          {[5, 4, 3, 2, 1].map(n => <Select.Option key={n} value={n}>{n}星</Select.Option>)}
        </Select>
        <Select style={{ width: 120 }} placeholder="状态" allowClear value={filters.status} onChange={v => { setFilters({ ...filters, status: v || '' }); fetchData(1, pagination.pageSize); }}>
          <Select.Option value="published">已发布</Select.Option>
          <Select.Option value="hidden">已隐藏</Select.Option>
          <Select.Option value="pending_review">待审核</Select.Option>
        </Select>
        <Button onClick={() => fetchData(1, pagination.pageSize)}>搜索</Button>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
    </div>
  );
};

export default ReviewList;
