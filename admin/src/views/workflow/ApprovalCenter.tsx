import React, { useState, useEffect } from 'react';
import { Card, Tabs, Table, Button, Space, Tag, message, Modal, Descriptions, Input, Timeline, Select } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { CheckCircleOutlined, CloseCircleOutlined, EyeOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { approvalApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: '待审批', color: 'processing' },
  approved: { label: '已通过', color: 'success' },
  rejected: { label: '已驳回', color: 'error' },
  cancelled: { label: '已取消', color: 'default' },
  expired: { label: '已过期', color: 'warning' },
};

const DOC_TYPES = [{ value: 'purchase_order', label: '采购单' }];

const statusTag = (status: string, display?: string) => {
  const meta = STATUS_META[status] || { label: status, color: 'default' };
  return <Tag color={meta.color}>{display || meta.label}</Tag>;
};

const ApprovalCenter: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'mine' | 'all'>('mine');
  const [mine, setMine] = useState<any[]>([]);
  const [mineCount, setMineCount] = useState(0);
  const [minePage, setMinePage] = useState(1);
  const [all, setAll] = useState<any[]>([]);
  const [allCount, setAllCount] = useState(0);
  const [allPage, setAllPage] = useState(1);
  const [filters, setFilters] = useState<{ status?: string; doc_type?: string }>({});
  const [loading, setLoading] = useState(false);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [comment, setComment] = useState('');

  const fetchMine = async (p = 1) => {
    setLoading(true);
    try {
      const res = await approvalApi.listApprovals({ mine: 1, status: 'pending', page: p, page_size: 10 });
      setMine(res.data?.results || []);
      setMineCount(res.data?.count || 0);
      setMinePage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  const fetchAll = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 10 };
      if (f.status) params.status = f.status;
      if (f.doc_type) params.doc_type = f.doc_type;
      const res = await approvalApi.listApprovals(params);
      setAll(res.data?.results || []);
      setAllCount(res.data?.count || 0);
      setAllPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchMine(1); }, []);

  const refresh = () => {
    fetchMine(1);
    if (activeTab === 'all' || all.length) fetchAll(1);
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    setComment('');
    try {
      const res = await approvalApi.approvalDetail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const handleAction = async (action: 'approve' | 'reject') => {
    if (!detail) return;
    try {
      if (action === 'approve') {
        await approvalApi.approve(detail.id, comment);
        message.success('已通过');
      } else {
        await approvalApi.reject(detail.id, comment);
        message.success('已驳回');
      }
      setDetailVisible(false);
      refresh();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns: ColumnsType<any> = [
    { title: '单据类型', dataIndex: 'doc_type_display', key: 'doc_type_display', width: 100 },
    { title: '单据', dataIndex: 'object_repr', key: 'object_repr', render: (v: string, r: any) => <a onClick={() => openDetail(r)}>{v || `#${r.object_id}`}</a> },
    { title: '审批流', dataIndex: 'flow_name', key: 'flow_name' },
    { title: '当前节点', dataIndex: 'current_node_name', key: 'current_node_name', render: (v: string) => v || '-' },
    { title: '状态', dataIndex: 'status', key: 'status', width: 90, render: (v: string, r: any) => statusTag(v, r.status_display) },
    { title: '发起人', dataIndex: 'created_by_name', key: 'created_by_name', width: 100, render: (v: string) => v || '-' },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 160, render: (v: string) => dayjs(v).format('YYYY-MM-DD HH:mm') },
    {
      title: '操作', key: 'action', width: 200,
      render: (_: any, record: any) => (
        <Space size="small">
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.status === 'pending' && (
            <>
              <Permission required="workflow:approval:approve">
                <Button type="link" size="small" icon={<CheckCircleOutlined />} onClick={() => openDetail(record)}>处理</Button>
              </Permission>
              <Permission required="workflow:approval:reject">
                <Button type="link" size="small" danger icon={<CloseCircleOutlined />} onClick={() => openDetail(record)}>驳回</Button>
              </Permission>
            </>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Card title="审批中心" style={{ margin: '16px 0' }}>
        <Tabs
          activeKey={activeTab}
          onChange={(key) => {
            const tab = key as 'mine' | 'all';
            setActiveTab(tab);
            if (tab === 'all') fetchAll(1);
          }}
          items={[
            {
              key: 'mine',
              label: '待我处理',
              children: (
                <Table
                  columns={columns}
                  dataSource={mine}
                  rowKey="id"
                  loading={loading}
                  pagination={{
                    current: minePage, pageSize: 10, total: mineCount,
                    onChange: (p) => fetchMine(p),
                  }}
                />
              ),
            },
            {
              key: 'all',
              label: '全部审批单',
              children: (
                <>
                  <Space style={{ marginBottom: 16 }} wrap>
                    <Select
                      style={{ width: 140 }}
                      placeholder="状态"
                      allowClear
                      value={filters.status}
                      onChange={(v) => setFilters({ ...filters, status: v })}
                    >
                      {Object.entries(STATUS_META).map(([k, m]) => <Select.Option key={k} value={k}>{m.label}</Select.Option>)}
                    </Select>
                    <Select
                      style={{ width: 140 }}
                      placeholder="单据类型"
                      allowClear
                      value={filters.doc_type}
                      onChange={(v) => setFilters({ ...filters, doc_type: v })}
                    >
                      {DOC_TYPES.map((d) => <Select.Option key={d.value} value={d.value}>{d.label}</Select.Option>)}
                    </Select>
                    <Button type="primary" onClick={() => fetchAll(1)}>查询</Button>
                  </Space>
                  <Table
                    columns={columns}
                    dataSource={all}
                    rowKey="id"
                    loading={loading}
                    pagination={{
                      current: allPage, pageSize: 10, total: allCount,
                      onChange: (p) => fetchAll(p),
                    }}
                  />
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title="审批详情"
        open={detailVisible}
        onCancel={() => setDetailVisible(false)}
        width={760}
        footer={
          detail?.status === 'pending'
            ? [
                <Permission key="reject" required="workflow:approval:reject">
                  <Button danger onClick={() => handleAction('reject')}>驳回</Button>
                </Permission>,
                <Permission key="approve" required="workflow:approval:approve">
                  <Button type="primary" onClick={() => handleAction('approve')}>通过</Button>
                </Permission>,
                <Button key="close" onClick={() => setDetailVisible(false)}>关闭</Button>,
              ]
            : <Button onClick={() => setDetailVisible(false)}>关闭</Button>
        }
      >
        {detail && (
          <div>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="单据类型">{detail.doc_type_display}</Descriptions.Item>
              <Descriptions.Item label="单据">{detail.object_repr || `#${detail.object_id}`}</Descriptions.Item>
              <Descriptions.Item label="审批流">{detail.flow_name}</Descriptions.Item>
              <Descriptions.Item label="当前节点">{detail.current_node_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="状态">{statusTag(detail.status, detail.status_display)}</Descriptions.Item>
              <Descriptions.Item label="发起人">{detail.created_by_name || '-'}</Descriptions.Item>
              {detail.context?.amount !== undefined && (
                <Descriptions.Item label="单据金额">¥{detail.context.amount}</Descriptions.Item>
              )}
              {detail.context?.partner_id !== undefined && (
                <Descriptions.Item label="供应商 ID">{detail.context.partner_id}</Descriptions.Item>
              )}
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>审批日志</div>
            {(detail.logs || []).length ? (
              <Timeline
                items={(detail.logs || []).map((l: any) => ({
                  color: l.action === 'reject' ? 'red' : l.action === 'approve' ? 'green' : 'blue',
                  children: (
                    <div>
                      <div style={{ fontWeight: 500 }}>
                        {l.action_display}{l.comment ? `：${l.comment}` : ''}
                      </div>
                      <div style={{ color: '#999', fontSize: 12 }}>
                        {l.username || '-'} · {dayjs(l.created_at).format('YYYY-MM-DD HH:mm')}
                      </div>
                    </div>
                  ),
                }))}
              />
            ) : <div style={{ color: '#999' }}>暂无日志</div>}

            {detail.status === 'pending' && (
              <div style={{ marginTop: 16 }}>
                <div style={{ marginBottom: 8, fontWeight: 500 }}>审批意见</div>
                <Input.TextArea
                  rows={3}
                  placeholder="请输入审批意见（可选）"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default ApprovalCenter;
