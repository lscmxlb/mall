import React, { useState } from 'react';
import {
  Button, Card, Descriptions, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Switch, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, useOptions, usePagedList, UserSelect } from './shared';

const { Option } = Select;

const BUCKET_STATES = [
  { value: 1, label: '已租入工厂' }, { value: 2, label: '工厂库存' },
  { value: 3, label: '运输在途' }, { value: 4, label: '门店满桶库存' },
  { value: 5, label: '在客户处' }, { value: 6, label: '门店空桶暂存' },
  { value: 7, label: '返厂运输在途' }, { value: 8, label: '工厂已收回' },
  { value: 9, label: '已归还租赁公司' }, { value: 10, label: '客户欠桶' },
  { value: 11, label: '已破损' }, { value: 12, label: '已丢失' },
];
const STATE_COLOR: Record<number, string> = {
  1: 'blue', 2: 'cyan', 3: 'orange', 4: 'green', 5: 'purple',
  6: 'gold', 7: 'orange', 8: 'cyan', 9: 'default', 10: 'red',
  11: 'red', 12: 'red',
};
const HOLDER_TYPES = [
  { value: 0, label: '未知' }, { value: 1, label: '租赁公司' },
  { value: 2, label: '工厂' }, { value: 3, label: '物流' },
  { value: 4, label: '门店' }, { value: 5, label: '客户' },
];
const DELIVERY_STATUS = [
  { value: 0, label: '待分配' }, { value: 1, label: '待配送' },
  { value: 2, label: '配送中' }, { value: 3, label: '已送达' },
  { value: 4, label: '已核销' }, { value: 5, label: '已取消' },
];
const STATUS_COLOR: Record<number, string> = {
  0: 'orange', 1: 'gold', 2: 'blue', 3: 'cyan', 4: 'green', 5: 'default',
};

const clean = (filters: Record<string, any>) => {
  const params: Record<string, any> = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params[key] = value;
  });
  return params;
};


const CompanySelect: React.FC<{
  value?: number;
  onChange?: (value: number | undefined) => void;
  style?: React.CSSProperties;
}> = ({ value, onChange, style }) => {
  const options = useOptions('/water/lease-companies/');
  return (
    <Select
      allowClear
      showSearch
      optionFilterProp="label"
      value={value}
      onChange={onChange}
      style={style || { width: 220 }}
      placeholder="选择租赁公司"
      options={options.map((row) => ({ value: row.id, label: row.company_name }))}
    />
  );
};

const bucketsColumns = (onDetail: (row: any) => void, onTransition: (row: any) => void) => [
  { title: '桶号', dataIndex: 'bucket_no', width: 170 },
  { title: '规格', dataIndex: 'spec', width: 80 },
  {
    title: '当前状态', dataIndex: 'current_state', width: 130,
    render: (v: number, row: any) => (
      <Tag color={STATE_COLOR[v]}>{row.state_display || BUCKET_STATES.find((s) => s.value === v)?.label || v}</Tag>
    ),
  },
  { title: '持有人', dataIndex: 'holder_type_display', width: 110 },
  { title: '租赁公司', dataIndex: 'lease_company_name', width: 150 },
  { title: '门店', dataIndex: 'store_name', width: 130 },
  { title: '客户', dataIndex: 'customer_name', width: 120 },
  { title: '周转次数', dataIndex: 'cycle_count', width: 90 },
  { title: '商品', dataIndex: 'product_name', width: 120 },
  {
    title: '操作', key: 'action', width: 140, fixed: 'right' as const,
    render: (_: any, row: any) => (
      <Space>
        <Button type="link" size="small" onClick={() => onDetail(row)}>详情</Button>
        <Button type="link" size="small" onClick={() => onTransition(row)}>流转</Button>
      </Space>
    ),
  },
];

const BucketsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [detail, setDetail] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);
  const [transitioning, setTransitioning] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water/buckets/', query),
    clean(filters),
    reloadToken,
  );

  const openDetail = async (row: any) => {
    setDetail(row);
    setLogs([]);
    try {
      const res = await apiClient.get(`/water/buckets/${row.id}/logs/`);
      setLogs(Array.isArray(res.data) ? res.data : res.data?.results || []);
    } catch {
      setLogs([]);
    }
  };

  const submitTransition = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/water/buckets/${transitioning.id}/transition/`, values);
      message.success('桶状态已流转');
      setTransitioning(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '流转失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 170 }}
          allowClear
          placeholder="当前状态"
          value={filters.current_state}
          onChange={(value) => setFilters((prev) => ({ ...prev, current_state: value }))}
        >
          {BUCKET_STATES.map((item) => <Option key={item.value} value={item.value}>{item.label}</Option>)}
        </Select>
        <Select
          style={{ width: 140 }}
          allowClear
          placeholder="持有人类型"
          value={filters.current_holder_type}
          onChange={(value) => setFilters((prev) => ({ ...prev, current_holder_type: value }))}
        >
          {HOLDER_TYPES.map((item) => <Option key={item.value} value={item.value}>{item.label}</Option>)}
        </Select>
        <UserSelect
          value={filters.customer}
          onChange={(value) => setFilters((prev) => ({ ...prev, customer: value }))}
          placeholder="按客户筛选"
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={bucketsColumns(openDetail, (row) => { setTransitioning(row); form.resetFields(); })}
        dataSource={list.rows}
        scroll={{ x: 1300 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={`桶详情 - ${detail?.bucket_no || ''}`}
        open={!!detail}
        width={760}
        footer={<Button onClick={() => setDetail(null)}>关闭</Button>}
        onCancel={() => setDetail(null)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={2} bordered>
              <Descriptions.Item label="桶号">{detail.bucket_no}</Descriptions.Item>
              <Descriptions.Item label="规格">{detail.spec}</Descriptions.Item>
              <Descriptions.Item label="当前状态">{detail.state_display}</Descriptions.Item>
              <Descriptions.Item label="持有人">{detail.holder_type_display}</Descriptions.Item>
              <Descriptions.Item label="租赁公司">{detail.lease_company_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="合同">{detail.lease_contract || '-'}</Descriptions.Item>
              <Descriptions.Item label="门店">{detail.store_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="客户">{detail.customer_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="周转次数">{detail.cycle_count}</Descriptions.Item>
              <Descriptions.Item label="押金已付">{detail.deposit_paid ? '是' : '否'}</Descriptions.Item>
            </Descriptions>
            <Table
              size="small"
              style={{ marginTop: 16 }}
              rowKey="id"
              dataSource={logs}
              pagination={false}
              columns={[
                { title: '时间', dataIndex: 'occurred_at', width: 170 },
                { title: '原状态', dataIndex: 'from_state_display', width: 120 },
                { title: '新状态', dataIndex: 'to_state_display', width: 120 },
                { title: '事件', dataIndex: 'event', width: 110 },
                { title: '操作人', dataIndex: 'operator_name', width: 100 },
                { title: '备注', dataIndex: 'remark' },
              ]}
            />
          </>
        )}
      </Modal>

      <Modal
        title={`桶流转 - ${transitioning?.bucket_no || ''}`}
        open={!!transitioning}
        onOk={submitTransition}
        onCancel={() => setTransitioning(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="to_state" label="目标状态" rules={[{ required: true }]}>
            <Select>
              {BUCKET_STATES.map((item) => <Option key={item.value} value={item.value}>{item.label}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="event" label="事件说明" rules={[{ required: true }]} initialValue="后台流转">
            <Input />
          </Form.Item>
          <Form.Item name="store" label="门店 ID（可选）">
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="customer" label="客户（可选）">
            <UserSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="remark" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const LeaseCompaniesTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [batchCompany, setBatchCompany] = useState<any>(null);
  const [form] = Form.useForm();
  const [batchForm] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water/lease-companies/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water/lease-companies/${editing.id}/`, values);
      } else {
        await apiClient.post('/water/lease-companies/', values);
      }
      message.success('租赁公司已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const submitBatch = async () => {
    const values = await batchForm.validateFields();
    try {
      const res = await apiClient.post(`/water/lease-companies/${batchCompany.id}/register_batch/`, values);
      message.success(`已登记 ${res.data?.created || 0} 个桶`);
      setBatchCompany(null);
      batchForm.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '登记失败');
    }
  };

  const columns = [
    { title: '公司名称', dataIndex: 'company_name', width: 180 },
    { title: '联系人', dataIndex: 'contact_name', width: 110 },
    { title: '电话', dataIndex: 'phone', width: 130 },
    { title: '累计租入', dataIndex: 'total_leased', width: 100 },
    { title: '累计归还', dataIndex: 'total_returned', width: 100 },
    { title: '当前持有', dataIndex: 'current_holding', width: 100 },
    { title: '在册桶数', dataIndex: 'bucket_count', width: 100 },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 160,
      render: (_: any, row: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setEditing(row); form.setFieldsValue(row); }}>编辑</Button>
          <Button type="link" size="small" onClick={() => { setBatchCompany(row); batchForm.resetFields(); }}>登记桶</Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增租赁公司</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1000 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={editing?.id ? '编辑租赁公司' : '新增租赁公司'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: true }}>
          <Form.Item name="company_name" label="公司名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="contact_name" label="联系人"><Input /></Form.Item>
          <Form.Item name="phone" label="联系电话" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="address" label="地址"><Input /></Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked"><Switch /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`批量登记桶 - ${batchCompany?.company_name || ''}`}
        open={!!batchCompany}
        onOk={submitBatch}
        onCancel={() => setBatchCompany(null)}
        destroyOnClose
      >
        <Form form={batchForm} layout="vertical" initialValues={{ prefix: 'BK', spec: '17L', factory_id: 0 }}>
          <Form.Item name="count" label="登记数量" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="prefix" label="桶号前缀"><Input /></Form.Item>
          <Form.Item name="spec" label="规格"><Input /></Form.Item>
          <Form.Item name="factory_id" label="工厂 ID"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="contract" label="合同 ID（可选）">
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="product" label="商品 ID（可选）">
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const LeaseContractsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [billingContract, setBillingContract] = useState<any>(null);
  const [form] = Form.useForm();
  const [billingForm] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water/lease-contracts/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water/lease-contracts/${editing.id}/`, values);
      } else {
        await apiClient.post('/water/lease-contracts/', values);
      }
      message.success('租赁合同已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const submitBilling = async () => {
    const values = await billingForm.validateFields();
    try {
      await apiClient.post(`/water/lease-contracts/${billingContract.id}/generate_billing/`, values);
      message.success('租赁账单已生成');
      setBillingContract(null);
      billingForm.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '生成失败');
    }
  };

  const columns = [
    { title: '合同号', dataIndex: 'contract_no', width: 160 },
    { title: '租赁公司', dataIndex: 'company_name', width: 180 },
    { title: '桶数', dataIndex: 'bucket_count', width: 80 },
    { title: '日单价', dataIndex: 'unit_price_daily', width: 100, render: amountText },
    { title: '开始日期', dataIndex: 'start_date', width: 120 },
    { title: '预计结束', dataIndex: 'expected_end_date', width: 120 },
    {
      title: '状态', dataIndex: 'status_display', width: 110,
      render: (v: string) => <Tag color={v === '租赁中' ? 'green' : 'default'}>{v}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 180,
      render: (_: any, row: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setEditing(row); form.setFieldsValue(row); }}>编辑</Button>
          <Button type="link" size="small" onClick={() => { setBillingContract(row); billingForm.resetFields(); }}>生成账单</Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <CompanySelect
          value={filters.lease_company}
          onChange={(value) => setFilters((prev) => ({ ...prev, lease_company: value }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增合同</Button>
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

      <Modal
        title={editing?.id ? '编辑租赁合同' : '新增租赁合同'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: 1, factory_id: 0, bucket_count: 0, unit_price_daily: 0 }}>
          <Form.Item name="contract_no" label="合同号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="lease_company" label="租赁公司" rules={[{ required: true }]}>
            <CompanySelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="factory_id" label="工厂 ID"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="bucket_count" label="桶数"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="unit_price_daily" label="日单价"><InputNumber min={0} precision={2} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="start_date" label="开始日期" rules={[{ required: true }]}>
            <Input placeholder="YYYY-MM-DD" />
          </Form.Item>
          <Form.Item name="expected_end_date" label="预计结束日期">
            <Input placeholder="YYYY-MM-DD" />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select>
              <Option value={0}>草稿</Option>
              <Option value={1}>租赁中</Option>
              <Option value={2}>已归还</Option>
              <Option value={3}>已取消</Option>
            </Select>
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`生成租赁账单 - ${billingContract?.contract_no || ''}`}
        open={!!billingContract}
        onOk={submitBilling}
        onCancel={() => setBillingContract(null)}
        destroyOnClose
      >
        <Form form={billingForm} layout="vertical">
          <Form.Item name="period_start" label="账期开始" rules={[{ required: true }]}>
            <Input placeholder="YYYY-MM-DD" />
          </Form.Item>
          <Form.Item name="period_end" label="账期结束" rules={[{ required: true }]}>
            <Input placeholder="YYYY-MM-DD" />
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const LeaseBillingsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water/lease-billings/', query),
    clean(filters),
    reloadToken,
  );

  const action = async (row: any, name: 'confirm' | 'mark_paid' | 'void') => {
    try {
      await apiClient.post(`/water/lease-billings/${row.id}/${name}/`, {});
      message.success('账单状态已更新');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '合同', dataIndex: 'contract', width: 80 },
    { title: '账期', key: 'period', width: 200, render: (_: any, row: any) => `${row.period_start} ~ ${row.period_end}` },
    { title: '租入桶数', dataIndex: 'leased_count', width: 100 },
    { title: '计费天数', dataIndex: 'billable_days', width: 100 },
    { title: '金额', dataIndex: 'amount', width: 120, render: amountText },
    { title: '状态', dataIndex: 'status_display', width: 100 },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    {
      title: '操作', key: 'action', width: 220,
      render: (_: any, row: any) => (
        <Space>
          {row.status === 0 && <Button type="link" size="small" onClick={() => action(row, 'confirm')}>确认</Button>}
          {row.status === 1 && <Button type="link" size="small" onClick={() => action(row, 'mark_paid')}>标记已付</Button>}
          {row.status !== 3 && (
            <Popconfirm title="确认作废该账单？" onConfirm={() => action(row, 'void')}>
              <Button type="link" size="small" danger>作废</Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <InputNumber
          min={1}
          style={{ width: 140 }}
          placeholder="合同 ID"
          value={filters.contract}
          onChange={(value) => setFilters((prev) => ({ ...prev, contract: value || undefined }))}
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

const DeliveryOrdersTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [assigning, setAssigning] = useState<any>(null);
  const [delivering, setDelivering] = useState<any>(null);
  const [verifyRow, setVerifyRow] = useState<any>(null);
  const [floorRow, setFloorRow] = useState<any>(null);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [form] = Form.useForm();
  const [deliverForm] = Form.useForm();
  const [verifyForm] = Form.useForm();
  const [floorForm] = Form.useForm();
  const deliveryMen = useOptions('/water-delivery/delivery-men/');
  const vehicles = useOptions('/water-delivery/vehicles/');
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/orders/', query),
    clean(filters),
    reloadToken,
  );

  const refresh = () => setReloadToken((v) => v + 1);

  const simpleAction = async (row: any, action: string, successText: string) => {
    try {
      await apiClient.post(`/water-delivery/orders/${row.id}/${action}/`, {});
      message.success(successText);
      refresh();
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const submitAssign = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/water-delivery/orders/${assigning.id}/assign/`, values);
      message.success('配送单已派单');
      setAssigning(null);
      form.resetFields();
      refresh();
    } catch (error: any) {
      message.error(error?.message || '派单失败');
    }
  };

  const submitDeliver = async () => {
    const values = await deliverForm.validateFields();
    const payload: Record<string, any> = {};
    if (values.gps_lat !== undefined && values.gps_lat !== null) payload.gps_lat = values.gps_lat;
    if (values.gps_lng !== undefined && values.gps_lng !== null) payload.gps_lng = values.gps_lng;
    const photos = String(values.proof_photo || '')
      .split(/[,，\s]+/)
      .map((item) => item.trim())
      .filter(Boolean);
    if (photos.length) payload.proof_photo = photos;
    try {
      await apiClient.post(`/water-delivery/orders/${delivering.id}/deliver/`, payload);
      message.success('已标记送达');
      setDelivering(null);
      deliverForm.resetFields();
      refresh();
    } catch (error: any) {
      message.error(error?.message || '标记送达失败');
    }
  };

  const openVerify = async (row: any) => {
    setVerifyRow(row);
    setAccounts([]);
    verifyForm.resetFields();
    verifyForm.setFieldsValue({
      verify_buckets: row.total_buckets,
      verify_type: row.delivery_type,
      verify_code: row.delivery_type === 1 ? row.pickup_code : '',
      consume_vehicle_stock: false,
    });
    try {
      const res = await apiClient.get('/water/ticket-accounts/', { user: row.user, page_size: 100 });
      const body = res.data;
      setAccounts(Array.isArray(body) ? body : body?.results || []);
    } catch {
      setAccounts([]);
    }
  };

  const submitVerify = async () => {
    const values = await verifyForm.validateFields();
    const bucketNos = String(values.bucket_nos || '')
      .split(/[,，\s]+/)
      .map((item) => item.trim())
      .filter(Boolean);
    const payload: Record<string, any> = {
      ticket_account: values.ticket_account,
      verify_type: values.verify_type,
      verify_code: values.verify_code || '',
      consume_vehicle_stock: !!values.consume_vehicle_stock,
    };
    if (values.verify_buckets !== undefined) payload.verify_buckets = values.verify_buckets;
    if (values.deposit_count !== undefined && values.deposit_count !== null) {
      payload.deposit_count = values.deposit_count;
    }
    if (bucketNos.length) payload.bucket_nos = bucketNos;
    try {
      const res = await apiClient.post(`/water-delivery/orders/${verifyRow.id}/verify/`, payload);
      message.success(res.data?.id ? '核销成功' : '核销完成');
      setVerifyRow(null);
      verifyForm.resetFields();
      refresh();
    } catch (error: any) {
      message.error(error?.message || '核销失败');
    }
  };

  const submitFloorFee = async () => {
    const values = await floorForm.validateFields();
    try {
      await apiClient.post(`/water-delivery/orders/${floorRow.id}/floor_fee/`, values);
      message.success('楼层费已生成');
      setFloorRow(null);
      floorForm.resetFields();
      refresh();
    } catch (error: any) {
      message.error(error?.message || '楼层费生成失败');
    }
  };

  const renderActions = (row: any) => {
    const canCancel = row.status !== 4 && row.status !== 5;
    const canVerify = row.delivery_type === 1
      ? row.status <= 3
      : row.status === 3;
    return (
      <Space size={0} wrap>
        {row.status === 0 && (
          <Button type="link" size="small" onClick={() => { setAssigning(row); form.resetFields(); }}>派单</Button>
        )}
        {row.status === 1 && (
          <Button type="link" size="small" onClick={() => simpleAction(row, 'accept', '已接单')}>接单</Button>
        )}
        {row.status <= 1 && (
          <Button type="link" size="small" onClick={() => simpleAction(row, 'start', '已开始配送')}>开始</Button>
        )}
        {row.status === 2 && (
          <Button
            type="link"
            size="small"
            onClick={() => { setDelivering(row); deliverForm.resetFields(); }}
          >
            送达
          </Button>
        )}
        {canVerify && (
          <Button type="link" size="small" onClick={() => openVerify(row)}>核销</Button>
        )}
        {canCancel && (
          <Button
            type="link"
            size="small"
            onClick={() => { setFloorRow(row); floorForm.resetFields(); floorForm.setFieldsValue({ unit_fee: 0, has_elevator: false }); }}
          >
            楼层费
          </Button>
        )}
        {canCancel && (
          <Popconfirm
            title="确认取消该配送单？"
            onConfirm={() => simpleAction(row, 'cancel', '配送单已取消')}
          >
            <Button type="link" size="small" danger>取消</Button>
          </Popconfirm>
        )}
      </Space>
    );
  };

  const columns = [
    { title: '配送单号', dataIndex: 'order_sn', width: 160 },
    { title: '用户', dataIndex: 'user_name', width: 110 },
    { title: '收货人', dataIndex: 'address_name', width: 110 },
    { title: '电话', dataIndex: 'address_phone', width: 130 },
    {
      title: '地址', key: 'address', ellipsis: true,
      render: (_: any, row: any) => `${row.province || ''}${row.city || ''}${row.district || ''}${row.address_detail || ''}`,
    },
    { title: '桶数', dataIndex: 'total_buckets', width: 80 },
    { title: '配送费', dataIndex: 'delivery_fee', width: 100, render: amountText },
    { title: '类型', dataIndex: 'delivery_type_display', width: 100 },
    { title: '配送员', dataIndex: 'delivery_man_name', width: 110 },
    { title: '车辆', dataIndex: 'vehicle_plate', width: 110 },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: number, row: any) => (
        <Tag color={STATUS_COLOR[v]}>{row.status_display || DELIVERY_STATUS.find((s) => s.value === v)?.label || v}</Tag>
      ),
    },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
    {
      title: '操作', key: 'action', width: 240, fixed: 'right' as const,
      render: (_: any, row: any) => renderActions(row),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 130 }}
          allowClear
          placeholder="配送状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          {DELIVERY_STATUS.map((item) => <Option key={item.value} value={item.value}>{item.label}</Option>)}
        </Select>
        <Select
          style={{ width: 120 }}
          allowClear
          placeholder="配送类型"
          value={filters.delivery_type}
          onChange={(value) => setFilters((prev) => ({ ...prev, delivery_type: value }))}
        >
          <Option value={1}>自提</Option>
          <Option value={2}>配送上门</Option>
        </Select>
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
        scroll={{ x: 1500 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={`配送单派单 - ${assigning?.order_sn || ''}`}
        open={!!assigning}
        onOk={submitAssign}
        onCancel={() => setAssigning(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="delivery_man" label="配送员">
            <Select allowClear options={deliveryMen.map((row) => ({ value: row.id, label: `${row.name}（${row.phone}）` }))} />
          </Form.Item>
          <Form.Item name="vehicle" label="配送车辆">
            <Select allowClear options={vehicles.map((row) => ({ value: row.id, label: row.plate_no }))} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`标记送达 - ${delivering?.order_sn || ''}`}
        open={!!delivering}
        onOk={submitDeliver}
        onCancel={() => setDelivering(null)}
        destroyOnClose
      >
        <Form form={deliverForm} layout="vertical">
          <Form.Item name="gps_lat" label="GPS 纬度">
            <InputNumber style={{ width: '100%' }} precision={6} placeholder="可选，例如 30.123456" />
          </Form.Item>
          <Form.Item name="gps_lng" label="GPS 经度">
            <InputNumber style={{ width: '100%' }} precision={6} placeholder="可选，例如 120.123456" />
          </Form.Item>
          <Form.Item name="proof_photo" label="送达凭证照片">
            <Input placeholder="多个地址用逗号分隔" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`配送单核销 - ${verifyRow?.order_sn || ''}`}
        open={!!verifyRow}
        onOk={submitVerify}
        onCancel={() => setVerifyRow(null)}
        width={560}
        destroyOnClose
      >
        <Form form={verifyForm} layout="vertical">
          <Form.Item name="ticket_account" label="水票账户" rules={[{ required: true, message: '请选择水票账户' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              placeholder={accounts.length ? '选择要扣减的水票账户' : '该客户暂无可用水票账户'}
              options={accounts.map((row) => ({
                value: row.id,
                label: `${row.ticket_no || `#${row.id}`} · 剩余 ${row.remaining_buckets} 桶`,
              }))}
            />
          </Form.Item>
          <Space size={16} style={{ display: 'flex' }}>
            <Form.Item name="verify_buckets" label="核销桶数" rules={[{ required: true }]} style={{ width: 160 }}>
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="deposit_count" label="实收押桶数" style={{ width: 160 }}>
              <InputNumber min={0} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="verify_type" label="核销方式" style={{ width: 160 }}>
              <Select
                options={[
                  { value: 1, label: '网点自提' },
                  { value: 2, label: '上门配送' },
                ]}
              />
            </Form.Item>
          </Space>
          <Form.Item name="verify_code" label="核销码（自提单必填）">
            <Input placeholder={verifyRow?.pickup_code ? `自提码：${verifyRow.pickup_code}` : '核销码'} />
          </Form.Item>
          <Form.Item name="bucket_nos" label="回收桶编号">
            <Input placeholder="多个桶号用逗号分隔，可留空" />
          </Form.Item>
          <Form.Item name="consume_vehicle_stock" label="同步扣减车辆满桶库存" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`楼层费补收 - ${floorRow?.order_sn || ''}`}
        open={!!floorRow}
        onOk={submitFloorFee}
        onCancel={() => setFloorRow(null)}
        destroyOnClose
      >
        <Form form={floorForm} layout="vertical">
          <Form.Item name="floor" label="楼层" rules={[{ required: true, message: '请输入楼层' }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="has_elevator" label="有电梯" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="unit_fee" label="每桶楼层费（元）" rules={[{ required: true }]}>
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="delivery_man" label="配送员">
            <Select allowClear options={deliveryMen.map((row) => ({ value: row.id, label: `${row.name}（${row.phone}）` }))} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WaterBuckets: React.FC = () => (
  <Card title="桶与配送" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'buckets', label: '物理桶实例', children: <BucketsTab /> },
        { key: 'companies', label: '租赁公司', children: <LeaseCompaniesTab /> },
        { key: 'contracts', label: '租赁合同', children: <LeaseContractsTab /> },
        { key: 'billings', label: '租赁计费', children: <LeaseBillingsTab /> },
        { key: 'deliveries', label: '配送单', children: <DeliveryOrdersTab /> },
      ]}
    />
  </Card>
);

export default WaterBuckets;