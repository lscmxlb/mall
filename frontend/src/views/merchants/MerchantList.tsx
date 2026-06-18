import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, Input, Select } from 'antd';
import { SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined, StopOutlined, CheckCircleOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';

const { Search } = Input;

interface Merchant {
  id: number;
  name: string;
  slug: string;
  status: string;
  rating: number;
  review_count: number;
  order_count: number;
  category_name?: string;
  city?: string;
  commission_rate: string;
  phone?: string;
  created_at: string;
}

const statusColors: Record<string, string> = {
  pending: 'orange',
  approved: 'green',
  suspended: 'red',
  rejected: 'default',
};

const statusLabels: Record<string, string> = {
  pending: '待审核',
  approved: '已通过',
  suspended: '已暂停',
  rejected: '已拒绝',
};

const MerchantList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<Merchant[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ status: '', search: '', city: '' });

  const fetchData = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (filters.status) params.status = filters.status;
      if (filters.search) params.search = filters.search;
      if (filters.city) params.city = filters.city;
      const res = await merchantApi.list(params);
      setData(res?.data?.results ?? res?.results ?? res?.data ?? []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch (e: any) {
      message.error('获取商户列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleDelete = async (id: number) => {
    try {
      await merchantApi.delete(id);
      message.success('删除成功');
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('删除失败');
    }
  };

  const handleToggleStatus = async (id: number, action: 'suspend' | 'resume') => {
    try {
      await merchantApi[action](id);
      message.success(action === 'suspend' ? '已暂停' : '已恢复');
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '商户名称', dataIndex: 'name', key: 'name', render: (v: string, r: Merchant) => <a onClick={() => navigate(`/merchants/${r.id}`)}>{v}</a> },
    { title: '类目', dataIndex: 'category_name', key: 'category_name' },
    { title: '城市', dataIndex: 'city', key: 'city' },
    { title: '评分', dataIndex: 'rating', key: 'rating', render: (v: number) => `${v} ★` },
    { title: '评价数', dataIndex: 'review_count', key: 'review_count' },
    { title: '订单数', dataIndex: 'order_count', key: 'order_count' },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v]}</Tag> },
    {
      title: '操作',
      key: 'action',
      render: (_: any, r: Merchant) => (
        <Space>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => navigate(`/merchants/${r.id}/edit`)}>编辑</Button>
          {r.status === 'approved' && (
            <Popconfirm title="确定暂停此商户？" onConfirm={() => handleToggleStatus(r.id, 'suspend')}>
              <Button type="link" size="small" icon={<StopOutlined />} danger>暂停</Button>
            </Popconfirm>
          )}
          {r.status === 'suspended' && (
            <Popconfirm title="确定恢复此商户？" onConfirm={() => handleToggleStatus(r.id, 'resume')}>
              <Button type="link" size="small" icon={<CheckCircleOutlined />}>恢复</Button>
            </Popconfirm>
          )}
          <Popconfirm title="确定删除此商户？" onConfirm={() => handleDelete(r.id)}>
            <Button type="link" size="small" icon={<DeleteOutlined />} danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Space>
          <Select style={{ width: 120 }} placeholder="状态" allowClear value={filters.status} onChange={v => { setFilters({ ...filters, status: v || '' }); fetchData(1, pagination.pageSize); }}>
            <Select.Option value="pending">待审核</Select.Option>
            <Select.Option value="approved">已通过</Select.Option>
            <Select.Option value="suspended">已暂停</Select.Option>
            <Select.Option value="rejected">已拒绝</Select.Option>
          </Select>
          <Search placeholder="搜索商户名称/电话" style={{ width: 250 }} value={filters.search} onChange={e => setFilters({ ...filters, search: e.target.value })} onSearch={() => fetchData(1, pagination.pageSize)} />
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => navigate('/merchants/create')}>新增商户</Button>
      </div>
      <Table
        columns={columns}
        dataSource={data}
        loading={loading}
        rowKey="id"
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showTotal: (t: number) => `共 ${t} 条`,
          onChange: (page, pageSize) => fetchData(page, pageSize),
        }}
      />
    </div>
  );
};

export default MerchantList;
