import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Tag, Modal, Form, Input, Select } from 'antd';
import { CheckOutlined, CloseOutlined, EyeOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { merchantApi } from '../../services/merchantApi';

const { TextArea } = Input;

const statusColors: Record<string, string> = { pending: 'orange', approved: 'green', rejected: 'red' };
const statusLabels: Record<string, string> = { pending: '待审核', approved: '已通过', rejected: '已拒绝' };

const ApplicationList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [reviewModal, setReviewModal] = useState<{ visible: boolean; id: number | null; action: 'approve' | 'reject' }>({ visible: false, id: null, action: 'approve' });

  const fetchData = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const res = await merchantApi.applications({ page, page_size: pageSize });
      setData(res?.data?.results ?? res?.results ?? res?.data ?? []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch {
      message.error('获取入驻申请列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleReview = async (comment: string) => {
    if (!reviewModal.id) return;
    try {
      if (reviewModal.action === 'approve') {
        await merchantApi.approveApplication(reviewModal.id, { review_comment: comment });
        message.success('申请已批准');
      } else {
        await merchantApi.rejectApplication(reviewModal.id, { review_comment: comment });
        message.success('申请已拒绝');
      }
      setReviewModal({ visible: false, id: null, action: 'approve' });
      fetchData(pagination.current, pagination.pageSize);
    } catch {
      message.error('操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '申请人', dataIndex: 'applicant_name', key: 'applicant_name' },
    { title: '申请店名', dataIndex: 'merchant_name', key: 'merchant_name', render: (v: string) => <a onClick={() => navigate(`/merchants/applications/${(data as any).find?.((d: any) => d.merchant_name === v)?.id}`)}>{v}</a> },
    { title: '类目', dataIndex: 'category_name', key: 'category_name' },
    { title: '营业执照号', dataIndex: 'license_number', key: 'license_number' },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v]}</Tag> },
    { title: '申请时间', dataIndex: 'created_at', key: 'created_at' },
    {
      title: '操作',
      key: 'action',
      render: (_: any, r: any) => (
        <Space>
          {r.status === 'pending' && (
            <>
              <Button type="link" size="small" icon={<CheckOutlined />} onClick={() => setReviewModal({ visible: true, id: r.id, action: 'approve' })}>通过</Button>
              <Button type="link" size="small" icon={<CloseOutlined />} danger onClick={() => setReviewModal({ visible: true, id: r.id, action: 'reject' })}>拒绝</Button>
            </>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
      <Modal title={reviewModal.action === 'approve' ? '审核通过' : '拒绝申请'} open={reviewModal.visible} onCancel={() => setReviewModal({ visible: false, id: null, action: 'approve' })} onOk={() => handleReview('')}>
        <Form.Item label="审核意见">
          <TextArea rows={3} placeholder="可选" />
        </Form.Item>
      </Modal>
    </div>
  );
};

export default ApplicationList;
