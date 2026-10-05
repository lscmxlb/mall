import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, Input, Select, Modal } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, StopOutlined, CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';

const { Search } = Input;
const { TextArea } = Input;

interface Merchant {
  id: number;
  code: string;
  name: string;
  status: string;
  status_display?: string;
  contact_name?: string;
  phone?: string;
  commission_rate: string | null;
  logo_url?: string | null;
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
  suspended: '已停用',
  rejected: '已驳回',
};

const MerchantList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<Merchant[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ status: '', search: '' });
  const [reviewModal, setReviewModal] = useState<{ id: number; action: 'approve' | 'reject' } | null>(null);
  const [reviewComment, setReviewComment] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const fetchData = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (filters.status) params.status = filters.status;
      if (filters.search) params.search = filters.search;
      const res = await merchantApi.list(params);
      setData(res?.data?.results ?? []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? 0 });
    } catch (e: any) {
      message.error('获取入驻商列表失败');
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
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const handleToggleStatus = async (id: number, action: 'suspend' | 'resume') => {
    try {
      await merchantApi[action](id);
      message.success(action === 'suspend' ? '已停用' : '已恢复');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const submitReview = async () => {
    if (!reviewModal) return;
    setSubmitting(true);
    try {
      await merchantApi[reviewModal.action](reviewModal.id, { comment: reviewComment });
      message.success(reviewModal.action === 'approve' ? '已审核通过' : '已驳回');
      setReviewModal(null);
      setReviewComment('');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    } finally {
      setSubmitting(false);
    }
  };

  const columns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 140 },
    { title: '入驻商名称', dataIndex: 'name', key: 'name', render: (v: string, r: Merchant) => <a onClick={() => navigate(`/merchants/${r.id}`)}>{v}</a> },
    { title: '联系人', dataIndex: 'contact_name', key: 'contact_name', render: (v: string) => v || '-' },
    { title: '联系电话', dataIndex: 'phone', key: 'phone', render: (v: string) => v || '-' },
    {
      title: '佣金率',
      dataIndex: 'commission_rate',
      key: 'commission_rate',
      render: (v: string | null) => (v ? `${(Number(v) * 100).toFixed(2)}%` : '按类目'),
    },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v]}</Tag> },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', render: (v: string) => (v ? new Date(v).toLocaleDateString() : '-') },
    {
      title: '操作',
      key: 'action',
      render: (_: any, r: Merchant) => (
        <Space size="small" wrap>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => navigate(`/merchants/${r.id}/edit`)}>编辑</Button>
          {r.status === 'pending' && (
            <>
              <Button type="link" size="small" icon={<CheckCircleOutlined />} onClick={() => { setReviewModal({ id: r.id, action: 'approve' }); setReviewComment(''); }}>通过</Button>
              <Button type="link" size="small" danger icon={<CloseCircleOutlined />} onClick={() => { setReviewModal({ id: r.id, action: 'reject' }); setReviewComment(''); }}>驳回</Button>
            </>
          )}
          {r.status === 'approved' && (
            <Popconfirm title="确定停用此入驻商？" onConfirm={() => handleToggleStatus(r.id, 'suspend')}>
              <Button type="link" size="small" icon={<StopOutlined />} danger>停用</Button>
            </Popconfirm>
          )}
          {r.status === 'suspended' && (
            <Popconfirm title="确定恢复此入驻商？" onConfirm={() => handleToggleStatus(r.id, 'resume')}>
              <Button type="link" size="small" icon={<CheckCircleOutlined />}>恢复</Button>
            </Popconfirm>
          )}
          <Popconfirm title="确定删除此入驻商？商品归属将改回自营。" onConfirm={() => handleDelete(r.id)}>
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
            <Select.Option value="suspended">已停用</Select.Option>
            <Select.Option value="rejected">已驳回</Select.Option>
          </Select>
          <Search placeholder="搜索编码/名称/联系人/电话" style={{ width: 280 }} value={filters.search} onChange={e => setFilters({ ...filters, search: e.target.value })} onSearch={() => fetchData(1, pagination.pageSize)} />
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => navigate('/merchants/create')}>新增入驻商</Button>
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
      <Modal
        title={reviewModal?.action === 'approve' ? '审核通过' : '驳回申请'}
        open={!!reviewModal}
        onOk={submitReview}
        onCancel={() => { setReviewModal(null); setReviewComment(''); }}
        confirmLoading={submitting}
        okText={reviewModal?.action === 'approve' ? '通过' : '驳回'}
        okButtonProps={{ danger: reviewModal?.action === 'reject' }}
        cancelText="取消"
      >
        <div style={{ marginTop: 16 }}>
          <label style={{ display: 'block', marginBottom: 8 }}>审核意见（可选）：</label>
          <TextArea rows={3} value={reviewComment} onChange={e => setReviewComment(e.target.value)} placeholder="填写审核意见" />
        </div>
      </Modal>
    </div>
  );
};

export default MerchantList;
