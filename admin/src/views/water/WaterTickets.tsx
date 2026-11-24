import React, { useState } from 'react';
import {
  Button, Card, Descriptions, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, usePagedList, UserSelect } from './shared';

const { Option } = Select;

const TICKET_TYPES = [
  { value: 1, label: '购买充值' },
  { value: 2, label: '核销扣减' },
  { value: 3, label: '买赠赠送' },
  { value: 4, label: '退款扣回' },
  { value: 5, label: '后台调整' },
  { value: 6, label: '券赠送' },
];

const DEPOSIT_STATUS: Record<number, string> = {
  0: '未支付', 1: '已支付', 2: '已退桶退款', 3: '豁免',
};
const DEPOSIT_STATUS_COLOR: Record<number, string> = {
  0: 'orange', 1: 'green', 2: 'blue', 3: 'default',
};

const listParams = (filters: Record<string, any>) => {
  const params: Record<string, any> = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params[key] = value;
  });
  return params;
};

const TicketAccountsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [adjusting, setAdjusting] = useState<any>(null);
  const [reconcile, setReconcile] = useState<any>(null);
  const [form] = Form.useForm();
  const params = listParams(filters);
  const list = usePagedList(
    (query) => apiClient.get('/water/ticket-accounts/', query),
    params,
    reloadToken,
  );

  const submitAdjust = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/water/ticket-accounts/${adjusting.id}/adjust/`, values);
      message.success('水票已调整');
      setAdjusting(null);
      form.resetFields();
      list.refresh();
    } catch (error: any) {
      message.error(error?.message || '调整失败');
    }
  };

  const openReconcile = async (record: any) => {
    try {
      const res = await apiClient.get(`/water/ticket-accounts/${record.id}/reconcile/`);
      setReconcile({ account: record, data: res.data });
    } catch (error: any) {
      message.error(error?.message || '对账失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'user_name', width: 130 },
    { title: '商品', dataIndex: 'product_name', render: (v: string) => v || '通用' },
    { title: '水票号', dataIndex: 'ticket_no', width: 150 },
    {
      title: '总/已用/剩余', key: 'buckets', width: 130,
      render: (_: any, row: any) => `${row.total_buckets} / ${row.used_buckets} / ${row.remaining_buckets}`,
    },
    {
      title: '可用', dataIndex: 'available_buckets', width: 80,
      render: (v: number) => <Tag color={v > 0 ? 'green' : 'default'}>{v}</Tag>,
    },
    {
      title: '有效期', dataIndex: 'valid_end', width: 180,
      render: (v: string, row: any) => `${row.valid_start || '-'} ~ ${v || '-'}`,
    },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: number, row: any) => (
        <Tag color={v === 1 ? 'green' : 'default'}>{row.status_display || (v === 1 ? '有效' : '已过期')}</Tag>
      ),
    },
    {
      title: '操作', key: 'action', width: 150, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setAdjusting(row); form.resetFields(); }}>调整</Button>
          <Button type="link" size="small" onClick={() => openReconcile(row)}>对账</Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按用户筛选"
        />
        <Select
          style={{ width: 140 }}
          allowClear
          placeholder="账户状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value={1}>有效</Option>
          <Option value={0}>已过期</Option>
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1100 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={`调整水票 - ${adjusting?.user_name || ''}`}
        open={!!adjusting}
        onOk={submitAdjust}
        onCancel={() => setAdjusting(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="change_buckets" label="调整桶数（正数增加，负数扣减）" rules={[{ required: true }]}>
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="remark" label="备注" initialValue="后台调整">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="水票对账"
        open={!!reconcile}
        footer={<Button onClick={() => setReconcile(null)}>关闭</Button>}
        onCancel={() => setReconcile(null)}
      >
        {reconcile && (
          <>
            <Descriptions size="small" column={1} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="用户">{reconcile.account.user_name}</Descriptions.Item>
              <Descriptions.Item label="水票号">{reconcile.account.ticket_no}</Descriptions.Item>
            </Descriptions>
            <pre style={{ background: '#fafafa', padding: 12, maxHeight: 320, overflow: 'auto' }}>
              {JSON.stringify(reconcile.data, null, 2)}
            </pre>
          </>
        )}
      </Modal>
    </div>
  );
};

const TicketLogsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water/ticket-logs/', query),
    listParams(filters),
    reloadToken,
  );

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'user_name', width: 120 },
    { title: '类型', dataIndex: 'type_display', width: 100 },
    {
      title: '变动', dataIndex: 'change_buckets', width: 80,
      render: (v: number) => <span style={{ color: v >= 0 ? '#389e0d' : '#cf1322' }}>{v > 0 ? `+${v}` : v}</span>,
    },
    {
      title: '变动前 → 后', key: 'before_after', width: 130,
      render: (_: any, row: any) => `${row.before_buckets} → ${row.after_buckets}`,
    },
    { title: '关联订单', dataIndex: 'order_id', width: 100 },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    { title: '时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按用户筛选"
        />
        <Select
          style={{ width: 150 }}
          allowClear
          placeholder="流水类型"
          value={filters.type}
          onChange={(value) => setFilters((prev) => ({ ...prev, type: value }))}
        >
          {TICKET_TYPES.map((item) => <Option key={item.value} value={item.value}>{item.label}</Option>)}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />
    </div>
  );
};

const DepositsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [action, setAction] = useState<'pay' | 'refund' | null>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water/deposits/', query),
    listParams(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/water/deposits/${action}/`, values);
      message.success(action === 'pay' ? '押金已登记' : '退桶退款已登记');
      setAction(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'user_name', width: 130 },
    { title: '桶数', dataIndex: 'deposit_count', width: 80 },
    { title: '押金金额', dataIndex: 'deposit_amount', width: 110, render: amountText },
    { title: '已付金额', dataIndex: 'paid_amount', width: 110, render: amountText },
    {
      title: '状态', dataIndex: 'status', width: 120,
      render: (v: number, row: any) => (
        <Tag color={DEPOSIT_STATUS_COLOR[v]}>{row.status_display || DEPOSIT_STATUS[v] || v}</Tag>
      ),
    },
    { title: '关联订单', dataIndex: 'order_id', width: 100 },
    { title: '支付单号', dataIndex: 'pay_order_id_text', ellipsis: true },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按用户筛选"
        />
        <Select
          style={{ width: 140 }}
          allowClear
          placeholder="押金状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          {Object.entries(DEPOSIT_STATUS).map(([value, label]) => (
            <Option key={value} value={Number(value)}>{label}</Option>
          ))}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setAction('pay'); form.resetFields(); }}>登记押金</Button>
        <Button danger onClick={() => { setAction('refund'); form.resetFields(); }}>退桶退款</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1100 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={action === 'pay' ? '登记押金' : '退桶退款'}
        open={!!action}
        onOk={submit}
        onCancel={() => setAction(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="user" label="用户" rules={[{ required: true }]}>
            <UserSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="count" label="桶数" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="amount" label="金额" rules={[{ required: true }]}>
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="remark" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const DepositLogsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water/deposit-logs/', query),
    listParams(filters),
    reloadToken,
  );

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'user', width: 90 },
    { title: '类型', dataIndex: 'type_display', width: 110 },
    { title: '桶数', dataIndex: 'bucket_count', width: 80 },
    { title: '金额', dataIndex: 'amount', width: 110, render: amountText },
    {
      title: '变更前 → 后', key: 'before_after', width: 130,
      render: (_: any, row: any) => `${row.before_count} → ${row.after_count}`,
    },
    { title: '操作人', dataIndex: 'operator', width: 120 },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    { title: '时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按用户筛选"
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />
    </div>
  );
};

const CreditsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [grantOpen, setGrantOpen] = useState(false);
  const [creditAction, setCreditAction] = useState<{ type: 'reserve' | 'release'; row: any } | null>(null);
  const [grantForm] = Form.useForm();
  const [changeForm] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water/credits/', query),
    listParams(filters),
    reloadToken,
  );

  const submitGrant = async () => {
    const values = await grantForm.validateFields();
    try {
      await apiClient.post('/water/credits/grant/', values);
      message.success('信用额度已发放');
      setGrantOpen(false);
      grantForm.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '发放失败');
    }
  };

  const submitChange = async () => {
    if (!creditAction) return;
    const values = await changeForm.validateFields();
    try {
      await apiClient.post(`/water/credits/${creditAction.row.id}/${creditAction.type}/`, values);
      message.success(creditAction.type === 'reserve' ? '额度已预占' : '额度已释放');
      setCreditAction(null);
      changeForm.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'user_name', width: 130 },
    { title: '商品', dataIndex: 'product_name', render: (v: string) => v || '通用' },
    { title: '总额度', dataIndex: 'credit_total', width: 100 },
    { title: '已使用', dataIndex: 'credit_used', width: 100 },
    {
      title: '可用', dataIndex: 'available', width: 90,
      render: (v: number) => <Tag color={v > 0 ? 'green' : 'default'}>{v}</Tag>,
    },
    { title: '更新时间', dataIndex: 'updated_at', width: 180 },
    {
      title: '操作', key: 'action', width: 140,
      render: (_: any, row: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setCreditAction({ type: 'reserve', row }); changeForm.resetFields(); }}>预占</Button>
          <Button type="link" size="small" onClick={() => { setCreditAction({ type: 'release', row }); changeForm.resetFields(); }}>释放</Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按用户筛选"
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setGrantOpen(true); grantForm.resetFields(); }}>发放额度</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal title="发放信用额度" open={grantOpen} onOk={submitGrant} onCancel={() => setGrantOpen(false)} destroyOnClose>
        <Form form={grantForm} layout="vertical">
          <Form.Item name="user" label="用户" rules={[{ required: true }]}>
            <UserSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="product" label="商品 ID（留空为通用额度）">
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="count" label="发放桶数" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={creditAction?.type === 'reserve' ? '预占额度' : '释放额度'}
        open={!!creditAction}
        onOk={submitChange}
        onCancel={() => setCreditAction(null)}
        destroyOnClose
      >
        <Form form={changeForm} layout="vertical">
          <Form.Item name="count" label="桶数" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const DebtsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water/debts/', query),
    listParams(filters),
    reloadToken,
  );

  const pay = async (row: any) => {
    try {
      await apiClient.post(`/water/debts/${row.id}/pay/`, {});
      message.success('欠桶已补缴');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '补缴失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'user_name', width: 130 },
    { title: '门店', dataIndex: 'store_name', width: 140 },
    { title: '商品', dataIndex: 'product_name', render: (v: string) => v || '-' },
    { title: '配送桶数', dataIndex: 'delivery_buckets', width: 100 },
    { title: '押桶数', dataIndex: 'deposit_count', width: 90 },
    { title: '欠桶数', dataIndex: 'debt_buckets', width: 90, render: (v: number) => <Tag color="red">{v}</Tag> },
    { title: '欠款金额', dataIndex: 'debt_amount', width: 110, render: amountText },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: number, row: any) => (
        <Tag color={v === 0 ? 'orange' : 'green'}>{row.status_display || (v === 0 ? '待补缴' : '已补缴')}</Tag>
      ),
    },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => row.status === 0 ? (
        <Popconfirm title="确认已线下补缴？" onConfirm={() => pay(row)}>
          <Button type="link" size="small">补缴</Button>
        </Popconfirm>
      ) : null,
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按用户筛选"
        />
        <Select
          style={{ width: 140 }}
          allowClear
          placeholder="欠桶状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value={0}>待补缴</Option>
          <Option value={1}>已补缴</Option>
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1200 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />
    </div>
  );
};

const VerifyRecordsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/ticket-verifies/', query),
    listParams(filters),
    reloadToken,
  );

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '客户', dataIndex: 'user_name', width: 140 },
    { title: '水票账户', dataIndex: 'ticket_account', width: 100 },
    { title: '核销方式', dataIndex: 'verify_type_display', width: 110 },
    { title: '核销桶数', dataIndex: 'verify_buckets', width: 100 },
    { title: '配送单', dataIndex: 'delivery_order', width: 100 },
    { title: '核销码', dataIndex: 'verify_code', width: 130 },
    { title: '核销门店', dataIndex: 'store', width: 100 },
    { title: '核销人', dataIndex: 'verify_by_name', width: 110 },
    { title: '核销时间', dataIndex: 'verify_time', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          style={{ width: 140 }}
          placeholder="核销方式"
          value={filters.verify_type}
          onChange={(value) => setFilters((prev) => ({ ...prev, verify_type: value }))}
        >
          <Option value={1}>网点自提</Option>
          <Option value={2}>上门配送</Option>
        </Select>
        <UserSelect
          value={filters.user}
          onChange={(value) => setFilters((prev) => ({ ...prev, user: value }))}
          placeholder="按客户筛选"
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1200 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />
    </div>
  );
};

const WaterTickets: React.FC = () => (
  <Card title="水票与押金" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'accounts', label: '水票账户', children: <TicketAccountsTab /> },
        { key: 'logs', label: '水票流水', children: <TicketLogsTab /> },
        { key: 'verify-records', label: '核销记录', children: <VerifyRecordsTab /> },
        { key: 'deposits', label: '押金单', children: <DepositsTab /> },
        { key: 'deposit-logs', label: '押金流水', children: <DepositLogsTab /> },
        { key: 'credits', label: '信用额度', children: <CreditsTab /> },
        { key: 'debts', label: '欠桶记录', children: <DebtsTab /> },
      ]}
    />
  </Card>
);

export default WaterTickets;