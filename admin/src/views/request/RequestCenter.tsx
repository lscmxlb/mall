import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Switch, Table, Tabs, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined, SyncOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { requestApi, userApi } from '../../services/api';

const PRIORITY: Record<string, { text: string; color: string }> = {
  low: { text: '低', color: 'default' },
  normal: { text: '普通', color: 'blue' },
  high: { text: '高', color: 'orange' },
  urgent: { text: '紧急', color: 'red' },
};
const STATUS: Record<string, { text: string; color: string }> = {
  new: { text: '新建', color: 'default' },
  in_progress: { text: '处理中', color: 'processing' },
  resolved: { text: '已解决', color: 'success' },
  closed: { text: '已关闭', color: 'default' },
  cancelled: { text: '已取消', color: 'error' },
};
const PRIORITY_OPTIONS = Object.entries(PRIORITY).map(([value, v]) => ({
  label: v.text, value,
}));

const tabFromPath = (path: string) => (path.includes('/request/types') ? 'types' : 'tickets');

const RequestCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [types, setTypes] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [keyword, setKeyword] = useState('');
  const [stats, setStats] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);

  const [typeModal, setTypeModal] = useState(false);
  const [typeEdit, setTypeEdit] = useState<any>(null);
  const [typeForm] = Form.useForm();
  const [ticketModal, setTicketModal] = useState(false);
  const [ticketForm] = Form.useForm();
  const [detail, setDetail] = useState<any>(null);
  const [updateForm] = Form.useForm();
  const [resolveForm] = Form.useForm();
  const [assignForm] = Form.useForm();
  const [escalateForm] = Form.useForm();

  const typeOptions = useMemo(
    () => types.filter((t) => t.is_active !== false).map((t) => ({
      label: `${t.name}（${t.code}）`, value: t.id,
    })), [types]);
  const userOptions = useMemo(
    () => users.map((u) => ({ label: u.full_name || u.username, value: u.id })), [users]);

  const after = (msg: string) => { message.success(msg); };

  const loadTypes = async () => {
    try {
      const res = await requestApi.types();
      setTypes(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载类型失败'); }
  };
  const loadTickets = async (p = page) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (statusFilter) params.status = statusFilter;
      if (keyword.trim()) params.q = keyword.trim();
      const [res, st] = await Promise.all([
        requestApi.tickets(params),
        requestApi.ticketStats(),
      ]);
      setTickets(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
      setStats(st.data);
    } catch (e: any) {
      message.error(e?.message || '加载工单失败');
    } finally { setLoading(false); }
  };
  const loadUsers = async () => {
    try {
      const res = await userApi.list({ page_size: 200 });
      setUsers(res.data?.results || []);
    } catch { /* ignore */ }
  };

  useEffect(() => {
    loadTypes();
    loadUsers();
  }, []);
  useEffect(() => {
    if (tab === 'tickets') loadTickets(1);
  }, [tab, statusFilter]);

  const openType = (row?: any) => {
    setTypeEdit(row || null);
    typeForm.resetFields();
    if (row) typeForm.setFieldsValue(row);
    else typeForm.setFieldsValue({ response_hours: 8, resolve_hours: 48, auto_escalate: true });
    setTypeModal(true);
  };
  const saveType = async () => {
    const values = await typeForm.validateFields();
    try {
      if (typeEdit) await requestApi.updateType(typeEdit.id, values);
      else await requestApi.createType(values);
      setTypeModal(false);
      after('工单类型已保存');
      loadTypes();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const saveTicket = async () => {
    const values = await ticketForm.validateFields();
    try {
      await requestApi.createTicket(values);
      setTicketModal(false);
      after('工单已创建');
      loadTickets(1);
    } catch (e: any) { message.error(e?.message || '创建失败'); }
  };

  const openDetail = async (row: any) => {
    try {
      const res = await requestApi.ticketDetail(row.id);
      setDetail(res.data);
      updateForm.resetFields();
      resolveForm.resetFields();
      assignForm.setFieldsValue({ assigned_to_id: res.data.assigned_to });
      escalateForm.resetFields();
    } catch (e: any) { message.error(e?.message || '加载工单失败'); }
  };
  const refreshDetail = async () => {
    if (!detail) return;
    const res = await requestApi.ticketDetail(detail.id);
    setDetail(res.data);
    loadTickets(page);
  };

  const severityTag = (row: any) => (
    <Space size={4}>
      {row.overdue_response && <Tag color="red">响应超时</Tag>}
      {row.overdue_resolve && <Tag color="volcano">解决超时</Tag>}
      {row.escalation_level > 0 && <Tag color="magenta">升级 {row.escalation_level}</Tag>}
    </Space>
  );

  const ticketColumns = [
    { title: '编号', dataIndex: 'code', width: 150 },
    { title: '摘要', dataIndex: 'summary', ellipsis: true },
    { title: '类型', dataIndex: 'request_type_name', width: 110 },
    {
      title: '优先级', dataIndex: 'priority', width: 90, render: (v: string) => (
        <Tag color={PRIORITY[v]?.color}>{PRIORITY[v]?.text || v}</Tag>
      ),
    },
    {
      title: '状态', dataIndex: 'status', width: 100, render: (v: string) => (
        <Tag color={STATUS[v]?.color}>{STATUS[v]?.text || v}</Tag>
      ),
    },
    { title: '处理人', dataIndex: 'assigned_to_name', width: 100 },
    { title: '解决时限', dataIndex: 'due_resolve_at', width: 150,
      render: (v: string) => (v ? dayjs(v).format('MM-DD HH:mm') : '-') },
    { title: '预警', width: 170, render: (_: any, row: any) => severityTag(row) },
    {
      title: '操作', width: 90, render: (_: any, row: any) => (
        <a onClick={() => openDetail(row)}>详情</a>
      ),
    },
  ];

  return (
    <div>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'tickets', label: '工单',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <Permission required="request:ticket:create">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      ticketForm.resetFields();
                      ticketForm.setFieldsValue({ priority: 'normal' });
                      setTicketModal(true);
                    }}>新建工单</Button>
                  </Permission>
                  <Permission required="request:ticket:escalate">
                    <Popconfirm title="扫描超时工单并自动升级？" onConfirm={async () => {
                      const res = await requestApi.slaScan();
                      after(`已升级 ${res.data?.escalated ?? 0} 个工单`);
                      loadTickets(1);
                    }}>
                      <Button icon={<SyncOutlined />}>超时扫描</Button>
                    </Popconfirm>
                  </Permission>
                  <Select allowClear placeholder="状态" style={{ width: 120 }}
                          value={statusFilter} onChange={setStatusFilter}
                          options={Object.entries(STATUS).map(([value, v]) => ({
                            label: v.text, value,
                          }))} />
                  <Input.Search allowClear placeholder="编号/摘要" style={{ width: 200 }}
                                value={keyword} onChange={(e) => setKeyword(e.target.value)}
                                onSearch={() => loadTickets(1)} />
                  <Button icon={<ReloadOutlined />} onClick={() => loadTickets(1)}>刷新</Button>
                </Space>
                {stats && (
                  <Space style={{ marginBottom: 12 }} wrap>
                    <Tag color="blue">总数 {stats.total ?? 0}</Tag>
                    <Tag color="processing">处理中 {stats.in_progress ?? 0}</Tag>
                    <Tag color="red">响应超时 {stats.overdue_response ?? 0}</Tag>
                    <Tag color="volcano">解决超时 {stats.overdue_resolve ?? 0}</Tag>
                  </Space>
                )}
                <Table
                  size="small" rowKey="id" loading={loading} dataSource={tickets}
                  columns={ticketColumns}
                  pagination={{
                    current: page, total: count, pageSize: 20,
                    onChange: (p) => loadTickets(p),
                  }}
                />
              </>
            ),
          },
          {
            key: 'types', label: '工单类型',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Permission required="request:type:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openType()}>
                      新建类型
                    </Button>
                  </Permission>
                </Space>
                <Table
                  size="small" rowKey="id" dataSource={types} pagination={false}
                  columns={[
                    { title: '编码', dataIndex: 'code', width: 130 },
                    { title: '名称', dataIndex: 'name' },
                    { title: '响应时限(h)', dataIndex: 'response_hours', width: 120 },
                    { title: '解决时限(h)', dataIndex: 'resolve_hours', width: 120 },
                    { title: '未结工单', dataIndex: 'open_count', width: 100 },
                    {
                      title: '自动升级', dataIndex: 'auto_escalate', width: 100,
                      render: (v: boolean) => (v ? '是' : '否'),
                    },
                    {
                      title: '状态', dataIndex: 'is_active', width: 90, render: (v: boolean) => (
                        <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>
                      ),
                    },
                    {
                      title: '操作', width: 130, render: (_: any, row: any) => (
                        <Space>
                          <Permission required="request:type:manage">
                            <a onClick={() => openType(row)}>编辑</a>
                          </Permission>
                          <Permission required="request:type:manage">
                            <Popconfirm title="停用该类型？" onConfirm={async () => {
                              await requestApi.deleteType(row.id); after('已停用'); loadTypes();
                            }}>
                              <a>停用</a>
                            </Popconfirm>
                          </Permission>
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
        ]}
      />

      <Modal title={typeEdit ? '编辑类型' : '新建类型'} open={typeModal}
             onCancel={() => setTypeModal(false)} onOk={saveType} destroyOnClose>
        <Form form={typeForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!typeEdit} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="response_hours" label="响应时限(h)" rules={[{ required: true }]}>
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="resolve_hours" label="解决时限(h)" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="auto_escalate" label="超时自动升级" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title="新建工单" open={ticketModal}
             onCancel={() => setTicketModal(false)} onOk={saveTicket} destroyOnClose width={560}>
        <Form form={ticketForm} layout="vertical">
          <Form.Item name="request_type_id" label="工单类型" rules={[{ required: true }]}>
            <Select options={typeOptions} />
          </Form.Item>
          <Form.Item name="summary" label="摘要" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述"><Input.TextArea rows={3} /></Form.Item>
          <Form.Item name="priority" label="优先级" rules={[{ required: true }]}>
            <Select options={PRIORITY_OPTIONS} />
          </Form.Item>
          <Form.Item name="assigned_to_id" label="处理人">
            <Select allowClear showSearch optionFilterProp="label" options={userOptions} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `${detail.code} ${detail.summary}` : '工单详情'}
        open={!!detail} width={640} onClose={() => setDetail(null)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={2} bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="类型">{detail.request_type_name}</Descriptions.Item>
              <Descriptions.Item label="状态">{STATUS[detail.status]?.text}</Descriptions.Item>
              <Descriptions.Item label="优先级">
                <Tag color={PRIORITY[detail.priority]?.color}>
                  {PRIORITY[detail.priority]?.text}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="处理人">
                {detail.assigned_to_name || '-'}
              </Descriptions.Item>
              <Descriptions.Item label="响应时限">
                {detail.due_response_at ? dayjs(detail.due_response_at).format('YYYY-MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="解决时限">
                {detail.due_resolve_at ? dayjs(detail.due_resolve_at).format('YYYY-MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="首次响应">
                {detail.first_response_at ? dayjs(detail.first_response_at).format('MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="解决时间">
                {detail.resolved_at ? dayjs(detail.resolved_at).format('MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="描述" span={2}>{detail.description || '-'}</Descriptions.Item>
            </Descriptions>

            <Space wrap style={{ marginBottom: 12 }}>
              <Permission required="request:ticket:manage">
                <Space.Compact>
                  <Select style={{ width: 180 }} placeholder="转派处理人"
                          options={userOptions} value={assignForm.getFieldValue('assigned_to_id')}
                          onChange={(v) => assignForm.setFieldsValue({ assigned_to_id: v })} />
                  <Button onClick={async () => {
                    try {
                      await requestApi.assignTicket(detail.id, {
                        assigned_to_id: assignForm.getFieldValue('assigned_to_id'),
                      });
                      after('已转派'); refreshDetail();
                    } catch (e: any) { message.error(e?.message || '转派失败'); }
                  }}>转派</Button>
                </Space.Compact>
              </Permission>
              {detail.status !== 'resolved' && detail.status !== 'closed' && (
                <Permission required="request:ticket:manage">
                  <Button onClick={() => resolveForm.setFieldsValue({})}>标记解决</Button>
                </Permission>
              )}
              {detail.status === 'resolved' && (
                <Permission required="request:ticket:manage">
                  <Button onClick={async () => {
                    await requestApi.closeTicket(detail.id); after('已关闭'); refreshDetail();
                  }}>关闭工单</Button>
                </Permission>
              )}
              <Permission required="request:ticket:escalate">
                <Button danger onClick={async () => {
                  try {
                    await requestApi.escalateTicket(detail.id, {
                      reason: escalateForm.getFieldValue('reason') || '人工升级',
                    });
                    after('已升级'); refreshDetail();
                  } catch (e: any) { message.error(e?.message || '升级失败'); }
                }}>升级</Button>
              </Permission>
            </Space>

            <Form form={resolveForm} layout="inline" style={{ marginBottom: 12 }}
                  onFinish={async (values) => {
                    try {
                      await requestApi.resolveTicket(detail.id, values);
                      after('工单已解决'); refreshDetail();
                    } catch (e: any) { message.error(e?.message || '操作失败'); }
                  }}>
              <Form.Item name="body"><Input placeholder="解决说明" style={{ width: 360 }} /></Form.Item>
              <Button htmlType="submit">提交解决</Button>
            </Form>

            <Form form={updateForm} layout="inline" style={{ marginBottom: 12 }}
                  onFinish={async (values) => {
                    try {
                      await requestApi.ticketUpdates(detail.id, values);
                      updateForm.resetFields(); after('已添加处理记录'); refreshDetail();
                    } catch (e: any) { message.error(e?.message || '添加失败'); }
                  }}>
              <Form.Item name="body" rules={[{ required: true }]}>
                <Input placeholder="处理记录" style={{ width: 320 }} />
              </Form.Item>
              <Form.Item name="is_internal" valuePropName="checked" initialValue={false}>
                <Switch checkedChildren="内部" unCheckedChildren="客户可见" />
              </Form.Item>
              <Button htmlType="submit">添加</Button>
            </Form>

            <Table
              size="small" rowKey="id" pagination={false}
              dataSource={detail.updates || []}
              columns={[
                { title: '时间', dataIndex: 'created_at', width: 140,
                  render: (v: string) => dayjs(v).format('MM-DD HH:mm') },
                { title: '记录', dataIndex: 'body' },
                { title: '类型', width: 90, render: (_: any, row: any) => (
                  row.is_escalation ? <Tag color="magenta">升级</Tag>
                    : row.is_internal ? <Tag>内部</Tag> : <Tag color="blue">客户</Tag>
                ) },
                { title: '人员', dataIndex: 'created_by_name', width: 90 },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default RequestCenter;
