import React, { useState, useEffect } from 'react';
import { Card, Tabs, Table, Button, Space, Tag, message, Modal, Descriptions, Input, Timeline, Select } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { CheckCircleOutlined, CloseCircleOutlined, EyeOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { approvalApi } from '../../services/api';
import { useUsers } from '../../components/m3/common';
import Permission from '../../components/auth/Permission';

const STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: '待审批', color: 'processing' },
  approved: { label: '已通过', color: 'success' },
  rejected: { label: '已驳回', color: 'error' },
  cancelled: { label: '已取消', color: 'default' },
  expired: { label: '已过期', color: 'warning' },
};

const DOC_TYPES = [
  { value: 'purchase_order', label: '采购单' },
  { value: 'production_order', label: '生产单' },
  { value: 'requisition', label: '采购申请' },
  { value: 'quotation', label: '报价单' },
  { value: 'sales_order', label: '销售订单' },
  { value: 'asset_depreciation', label: '资产折旧' },
];

const NODE_STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: '待处理', color: 'processing' },
  approved: { label: '已通过', color: 'success' },
  rejected: { label: '已驳回', color: 'error' },
  skipped: { label: '已跳过', color: 'default' },
  expired: { label: '已超时', color: 'warning' },
};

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

  const users = useUsers();
  const [actionType, setActionType] = useState<'add' | 'reassign' | 'return' | null>(null);
  const [actionUser, setActionUser] = useState<number | undefined>();
  const [actionNode, setActionNode] = useState<number | undefined>();
  const [actionComment, setActionComment] = useState('');
  const [actionLoading, setActionLoading] = useState(false);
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

  const openAction = (type: 'add' | 'reassign' | 'return') => {
    setActionType(type);
    setActionUser(undefined);
    setActionNode(undefined);
    setActionComment('');
  };

  const submitAction = async () => {
    if (!detail || !actionType) return;
    setActionLoading(true);
    try {
      if (actionType === 'add') {
        if (!actionUser) throw new Error('请选择加签审批人');
        const res = await approvalApi.addSign(detail.id, {
          user_id: actionUser, node_id: detail.current_node || undefined, comment: actionComment,
        });
        setDetail(res.data);
        message.success('已加签');
      } else if (actionType === 'reassign') {
        if (!actionUser) throw new Error('请选择转办接收人');
        const res = await approvalApi.reassign(detail.id, {
          to_user_id: actionUser, node_id: detail.current_node || undefined, comment: actionComment,
        });
        setDetail(res.data);
        message.success('已转办');
      } else {
        if (!actionNode) throw new Error('请选择退回节点');
        const res = await approvalApi.returnTo(detail.id, {
          node_id: actionNode, comment: actionComment,
        });
        setDetail(res.data);
        message.success('已退回');
      }
      setActionType(null);
      refresh();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
    setActionLoading(false);
  };

  const currentOrder = (detail?.flow_nodes || []).find((n: any) => n.id === detail?.current_node)?.order;
  const returnTargets = (detail?.flow_nodes || []).filter(
    (n: any) => n.node_type !== 'auto' && (currentOrder === undefined || n.order < currentOrder),
  );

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
                <Button key="return" disabled={!returnTargets.length} onClick={() => openAction('return')}>退回</Button>,
                <Button key="reassign" onClick={() => openAction('reassign')}>转办</Button>,
                <Button key="add" onClick={() => openAction('add')}>加签</Button>,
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

            {(detail.node_states || []).length > 0 && (
              <>
                <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>节点进度</div>
                <Space wrap size={[8, 8]}>
                  {(detail.node_states || []).map((s: any) => {
                    const meta = NODE_STATUS_META[s.status] || { label: s.status_display, color: 'default' };
                    return (
                      <Tag key={s.id} color={meta.color}>
                        {s.node_order}. {s.node_name} · {meta.label}
                      </Tag>
                    );
                  })}
                </Space>
              </>
            )}

            {(detail.votes || []).length > 0 && (
              <>
                <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>会签意见</div>
                <Table
                  size="small"
                  rowKey="id"
                  pagination={false}
                  dataSource={detail.votes || []}
                  columns={[
                    { title: '节点', dataIndex: 'node_name', key: 'node_name' },
                    { title: '审批人', dataIndex: 'username', key: 'username', width: 120 },
                    {
                      title: '结论', dataIndex: 'decision_display', key: 'decision_display', width: 90,
                      render: (v: string, r: any) => <Tag color={r.decision === 'approve' ? 'green' : 'red'}>{v}</Tag>,
                    },
                    { title: '意见', dataIndex: 'comment', key: 'comment', render: (v: string) => v || '-' },
                  ]}
                />
              </>
            )}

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

      <Modal
        title={actionType === 'add' ? '加签' : actionType === 'reassign' ? '转办' : '退回'}
        open={actionType !== null}
        onCancel={() => setActionType(null)}
        onOk={submitAction}
        confirmLoading={actionLoading}
        okText="确定"
      >
        {actionType === 'return' ? (
          <div style={{ marginBottom: 12 }}>
            <div style={{ marginBottom: 8 }}>退回节点</div>
            <Select
              style={{ width: '100%' }}
              placeholder="选择要退回的节点"
              value={actionNode}
              onChange={setActionNode}
            >
              {returnTargets.map((n: any) => (
                <Select.Option key={n.id} value={n.id}>{n.order}. {n.name}</Select.Option>
              ))}
            </Select>
            {!returnTargets.length && (
              <div style={{ color: '#999', marginTop: 8 }}>当前节点之前没有可退回的人工节点</div>
            )}
          </div>
        ) : (
          <div style={{ marginBottom: 12 }}>
            <div style={{ marginBottom: 8 }}>{actionType === 'add' ? '加签审批人' : '转办接收人'}</div>
            <Select
              showSearch
              style={{ width: '100%' }}
              optionFilterProp="children"
              placeholder="选择用户"
              value={actionUser}
              onChange={setActionUser}
            >
              {users.map((u: any) => (
                <Select.Option key={u.id} value={u.id}>{u.name || u.username}</Select.Option>
              ))}
            </Select>
          </div>
        )}
        <div style={{ marginBottom: 8 }}>说明</div>
        <Input.TextArea
          rows={3}
          placeholder="请输入说明（可选）"
          value={actionComment}
          onChange={(e) => setActionComment(e.target.value)}
        />
      </Modal>
    </div>
  );
};

export default ApprovalCenter;
