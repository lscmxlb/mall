import React, { useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, useOptions, usePagedList, UserSelect } from './shared';

const { Option } = Select;

const clean = (filters: Record<string, any>) => {
  const params: Record<string, any> = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params[key] = value;
  });
  return params;
};

const CARD_STATUS: Record<number, string> = {
  0: '待核销', 1: '已核销', 2: '退款中', 3: '已作废', 4: '已过期',
};
const CARD_STATUS_COLOR: Record<number, string> = {
  0: 'gold', 1: 'green', 2: 'orange', 3: 'default', 4: 'red',
};
const BATCH_STATUS: Record<number, string> = { 0: '未启用', 1: '已启用', 2: '已作废' };
const ACCOUNT_TYPES = [
  { value: 1, label: '公司' }, { value: 2, label: '个人' }, { value: 3, label: '事业部' },
];
const ONBOARD_STATUS: Record<number, string> = {
  0: '未进件', 1: '草稿', 2: '已上送', 3: '审核中', 4: '审核拒绝',
  5: '入网成功', 6: '签约中', 7: '签约完成', 8: '签约拒绝',
};
const ONBOARD_OPTIONS = Object.entries(ONBOARD_STATUS).map(([value, label]) => ({
  value: Number(value), label,
}));
const onboardColor = (v: number) => {
  if (v === 5 || v === 7) return 'green';
  if (v === 4 || v === 8) return 'red';
  if (v >= 2) return 'blue';
  return 'default';
};
const WITHDRAW_STATUS: Record<number, { color: string; text: string }> = {
  0: { color: 'orange', text: '待审核' },
  1: { color: 'green', text: '已通过' },
  2: { color: 'red', text: '已拒绝' },
};

const FacesTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/stored-cards/faces/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/stored-cards/faces/${editing.id}/`, values);
      } else {
        await apiClient.post('/stored-cards/faces/', values);
      }
      message.success('储值卡面已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const remove = async (row: any) => {
    try {
      await apiClient.delete(`/stored-cards/faces/${row.id}/`);
      message.success('已删除');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '卡面名称', dataIndex: 'name' },
    { title: '面额', dataIndex: 'face_value', width: 110, render: amountText },
    { title: '售价', dataIndex: 'sale_price', width: 110, render: amountText },
    { title: '分成比例(%)', dataIndex: 'reward_ratio', width: 120 },
    { title: '关联商品', dataIndex: 'product', width: 100 },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: number) => <Tag color={v === 1 ? 'green' : 'default'}>{v === 1 ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 140,
      render: (_: any, row: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setEditing(row); form.setFieldsValue(row); }}>编辑</Button>
          <Popconfirm title="确认删除该卡面？" onConfirm={() => remove(row)}>
            <Button type="link" size="small" danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增卡面</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
      <Modal
        title={editing?.id ? '编辑储值卡面' : '新增储值卡面'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: 1, reward_ratio: 0 }}>
          <Form.Item name="name" label="卡面名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="face_value" label="面额" rules={[{ required: true }]}>
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="sale_price" label="线上售价" rules={[{ required: true }]}>
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="product" label="关联商品 ID"><InputNumber min={1} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="reward_ratio" label="线下分成比例(%)">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select><Option value={1}>启用</Option><Option value={0}>停用</Option></Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const BatchesTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [creating, setCreating] = useState(false);
  const [keyModal, setKeyModal] = useState<any>(null);
  const [form] = Form.useForm();
  const faces = useOptions('/stored-cards/faces/');
  const list = usePagedList(
    (query) => apiClient.get('/stored-cards/batches/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post('/stored-cards/batches/', values);
      message.success('批次已创建并生成卡密');
      setCreating(false);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '创建失败');
    }
  };

  const action = async (row: any, name: 'enable' | 'void') => {
    try {
      await apiClient.post(`/stored-cards/batches/${row.id}/${name}/`, {});
      message.success('批次状态已更新');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const showKeys = async (row: any) => {
    try {
      const res = await apiClient.get(`/stored-cards/batches/${row.id}/print_keys/`, { limit: 200 });
      setKeyModal(res.data);
    } catch (error: any) {
      message.error(error?.message || '读取卡密失败');
    }
  };

  const columns = [
    { title: '批次号', dataIndex: 'batch_no', width: 170 },
    { title: '卡面', dataIndex: 'face_name', width: 130 },
    { title: '面额', dataIndex: 'face_value', width: 100, render: amountText },
    { title: '总数', dataIndex: 'total', width: 80 },
    { title: '待核销', dataIndex: 'pending_count', width: 90 },
    { title: '已核销', dataIndex: 'redeemed_count', width: 90 },
    {
      title: '归属人', dataIndex: 'owner_username', width: 120,
      render: (v: string, row: any) => v || row.owner_name || '-',
    },
    {
      title: '状态', dataIndex: 'enabled_status', width: 100,
      render: (v: number) => <Tag color={v === 1 ? 'green' : v === 2 ? 'default' : 'orange'}>{BATCH_STATUS[v] || v}</Tag>,
    },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
    {
      title: '操作', key: 'action', width: 220,
      render: (_: any, row: any) => (
        <Space>
          {row.enabled_status === 0 && <Button type="link" size="small" onClick={() => action(row, 'enable')}>启用</Button>}
          {row.enabled_status !== 2 && (
            <Popconfirm title="确认作废该批次？" onConfirm={() => action(row, 'void')}>
              <Button type="link" size="small" danger>作废</Button>
            </Popconfirm>
          )}
          <Button type="link" size="small" onClick={() => showKeys(row)}>查看卡密</Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setCreating(true); form.resetFields(); }}>生成批次</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1250 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
      <Modal title="生成储值卡批次" open={creating} onOk={submit} onCancel={() => setCreating(false)} destroyOnClose>
        <Form form={form} layout="vertical" initialValues={{ owner_level_id: 0, division_uid: 0 }}>
          <Form.Item name="face" label="卡面" rules={[{ required: true }]}>
            <Select options={faces.map((row) => ({ value: row.id, label: `${row.name}（${row.face_value} 元）` }))} />
          </Form.Item>
          <Form.Item name="total" label="生成数量" rules={[{ required: true }]}>
            <InputNumber min={1} max={10000} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="owner" label="归属用户"><UserSelect style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="owner_name" label="归属人名称"><Input /></Form.Item>
          <Form.Item name="owner_level_id" label="归属层级 ID"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="division_uid" label="事业部 UID"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="reward_ratio" label="分成比例(%)">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title={`卡密 - ${keyModal?.batch_no || ''}`}
        open={!!keyModal}
        width={700}
        footer={<Button onClick={() => setKeyModal(null)}>关闭</Button>}
        onCancel={() => setKeyModal(null)}
      >
        <Table
          size="small"
          rowKey="card_no"
          dataSource={keyModal?.items || []}
          pagination={false}
          columns={[
            { title: '卡号', dataIndex: 'card_no' },
            { title: '卡密', dataIndex: 'key' },
            { title: '状态', dataIndex: 'status', width: 90 },
          ]}
        />
      </Modal>
    </div>
  );
};

const CardsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/stored-cards/cards/', query),
    clean({ ...filters, search: keyword }),
    reloadToken,
  );

  const columns = [
    { title: '卡号', dataIndex: 'card_no', width: 170 },
    { title: '卡面', dataIndex: 'face_name', width: 130 },
    { title: '面额', dataIndex: 'face_value', width: 100, render: amountText },
    { title: '批次', dataIndex: 'batch_no', width: 160 },
    { title: '来源', dataIndex: 'source', width: 90 },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: number) => <Tag color={CARD_STATUS_COLOR[v]}>{CARD_STATUS[v] || v}</Tag>,
    },
    { title: '核销人', dataIndex: 'redeem_user', width: 90 },
    { title: '核销时间', dataIndex: 'redeem_time', width: 180 },
    { title: '返佣', dataIndex: 'reward_amount', width: 100, render: amountText },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          style={{ width: 220 }}
          allowClear
          placeholder="卡号 / 支付单号"
          value={keyword}
          onChange={(event) => setKeyword(event.target.value)}
          onSearch={() => setReloadToken((v) => v + 1)}
        />
        <Select
          style={{ width: 130 }}
          allowClear
          placeholder="卡状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          {Object.entries(CARD_STATUS).map(([value, label]) => (
            <Option key={value} value={Number(value)}>{label}</Option>
          ))}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1150 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
    </div>
  );
};

const AccountsTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water-split/accounts/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water-split/accounts/${editing.id}/`, values);
      } else {
        await apiClient.post('/water-split/accounts/', values);
      }
      message.success('分账账户已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '账户名称', dataIndex: 'account_name', width: 180 },
    { title: '类型', dataIndex: 'account_type_display', width: 100 },
    { title: '联系人', dataIndex: 'contact_name', width: 110 },
    { title: '电话', dataIndex: 'phone', width: 130 },
    { title: '开户行', dataIndex: 'bank_name', width: 160 },
    { title: '银行账号', dataIndex: 'bank_account', width: 180 },
    { title: '提现费率', dataIndex: 'withdraw_fee_rate', width: 100 },
    {
      title: '银盛进件', dataIndex: 'ysepay_onboard_status', width: 110,
      render: (v: number) => <Tag color={onboardColor(v)}>{ONBOARD_STATUS[v] || v}</Tag>,
    },
    { title: '银盛商户号', dataIndex: 'ysepay_merc_id', width: 160 },
    { title: '银盛客户号', dataIndex: 'ysepay_cust_id', width: 150 },
    { title: '最近错误', dataIndex: 'ysepay_last_error', width: 200, ellipsis: true },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button type="link" size="small" onClick={() => { setEditing(row); form.setFieldsValue(row); }}>编辑</Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增分账账户</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1850 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
      <Modal
        title={editing?.id ? '编辑分账账户' : '新增分账账户'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ account_type: 1, withdraw_fee_rate: 0.01, status: true }}>
          <Form.Item name="account_name" label="账户名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="account_type" label="账户类型">
            <Select options={ACCOUNT_TYPES} />
          </Form.Item>
          <Form.Item name="ref_id" label="关联业务 ID"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="contact_name" label="联系人"><Input /></Form.Item>
          <Form.Item name="phone" label="联系电话"><Input /></Form.Item>
          <Form.Item name="bank_name" label="开户行"><Input /></Form.Item>
          <Form.Item name="bank_account" label="银行账号"><Input /></Form.Item>
          <Form.Item name="withdraw_fee_rate" label="提现费率（0.01 = 1%）">
            <InputNumber min={0} max={1} step={0.001} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="ysepay_onboard_status" label="银盛进件状态">
            <Select options={ONBOARD_OPTIONS} />
          </Form.Item>
          <Form.Item name="ysepay_merc_id" label="银盛商户号"><Input /></Form.Item>
          <Form.Item name="ysepay_remote_status" label="银盛侧状态原值"><Input /></Form.Item>
          <Form.Item name="ysepay_third_flow_id" label="业务流水号"><Input /></Form.Item>
          <Form.Item name="ysepay_sys_flow_id" label="入网申请流水号"><Input /></Form.Item>
          <Form.Item name="ysepay_cust_id" label="银盛客户号"><Input /></Form.Item>
          <Form.Item name="ysepay_sign_id" label="合同签约ID"><Input /></Form.Item>
          <Form.Item name="ysepay_auth_id" label="银盛权限ID"><Input /></Form.Item>
          <Form.Item name="ysepay_last_error" label="最近错误"><Input /></Form.Item>
          <Form.Item name="status" label="状态">
            <Select><Option value={true}>启用</Option><Option value={false}>停用</Option></Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const SplitRulesTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [detail, setDetail] = useState<any>(null);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/rules/', query),
    {},
    reloadToken,
  );

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '规则名称', dataIndex: 'rule_name' },
    { title: '商品', dataIndex: 'product_name', render: (v: string) => v || '全局默认' },
    { title: '地区', dataIndex: 'region_name', render: (v: string) => v || '全部地区' },
    { title: '分账项', key: 'items', width: 90, render: (_: any, row: any) => (row.items || []).length },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => <Button type="link" size="small" onClick={() => setDetail(row)}>查看明细</Button>,
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
      <Modal
        title={`分账明细 - ${detail?.rule_name || ''}`}
        open={!!detail}
        width={760}
        footer={<Button onClick={() => setDetail(null)}>关闭</Button>}
        onCancel={() => setDetail(null)}
      >
        <Table
          size="small"
          rowKey="id"
          dataSource={detail?.items || []}
          pagination={false}
          columns={[
            { title: '分账方', dataIndex: 'account_name' },
            { title: '资金池', dataIndex: 'fund_pool_code', width: 120 },
            { title: '模式', dataIndex: 'amount_mode', width: 90, render: (v: number) => (v === 1 ? '固定金额' : '百分比') },
            { title: '值', dataIndex: 'amount_value', width: 100 },
            { title: '代管', dataIndex: 'is_custody', width: 70, render: (v: boolean) => (v ? '是' : '否') },
            { title: '补贴', dataIndex: 'is_subsidy', width: 70, render: (v: boolean) => (v ? '是' : '否') },
          ]}
        />
      </Modal>
    </div>
  );
};

const SplitOrdersTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/orders/', query),
    clean(filters),
    reloadToken,
  );

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '商城订单', dataIndex: 'order_sn', width: 160 },
    { title: '地区', dataIndex: 'region_name', width: 120 },
    { title: '总金额', dataIndex: 'total_amount', width: 110, render: amountText },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: number, row: any) => <Tag color={v === 1 ? 'green' : v === 2 ? 'red' : 'orange'}>{row.status_display}</Tag>,
    },
    { title: '结算时间', dataIndex: 'settle_time', width: 180 },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 130 }}
          allowClear
          placeholder="结算状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value={0}>待结算</Option>
          <Option value={1}>已结算</Option>
          <Option value={2}>已退款</Option>
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
    </div>
  );
};

const SplitRecordsTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/records/', query),
    {},
    reloadToken,
  );

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '分账单', dataIndex: 'split_order', width: 90 },
    { title: '分账方', dataIndex: 'account_name', width: 170 },
    { title: '资金池', dataIndex: 'fund_pool_code', width: 120 },
    { title: '总金额', dataIndex: 'gross_amount', width: 110, render: amountText },
    { title: '手续费', dataIndex: 'fee_amount', width: 100, render: amountText },
    { title: '净额', dataIndex: 'net_amount', width: 110, render: amountText },
    { title: '结算状态', dataIndex: 'settle_status_display', width: 100 },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1100 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
    </div>
  );
};

const RefundTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/refund-logs/', query),
    {},
    reloadToken,
  );

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1200 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '分账单', dataIndex: 'split_order', width: 90 },
          { title: '订单', dataIndex: 'order', width: 90 },
          { title: '售后单', dataIndex: 'refund_id', width: 90 },
          { title: '本次退款', dataIndex: 'refund_price', width: 110, render: amountText },
          { title: '订单实付', dataIndex: 'order_pay_price', width: 110, render: amountText },
          { title: '扣回比例', dataIndex: 'ratio_delta', width: 100 },
          { title: '累计比例', dataIndex: 'cum_ratio', width: 100 },
          {
            title: '全额退款', dataIndex: 'is_full', width: 100,
            render: (v: boolean) => <Tag color={v ? 'red' : 'default'}>{v ? '是' : '否'}</Tag>,
          },
          { title: '时间', dataIndex: 'created_at', width: 180 },
        ]}
      />
    </div>
  );
};

const BalanceTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const list = usePagedList(
    (query) => apiClient.get('/water-split/balances/', query),
    {},
    reloadToken,
  );

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1200 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '分账方', dataIndex: 'account_name', width: 200 },
          { title: '累计应收', dataIndex: 'total_income', width: 130, render: amountText },
          { title: '累计已结算', dataIndex: 'total_settled', width: 130, render: amountText },
          { title: '累计手续费', dataIndex: 'total_fee', width: 130, render: amountText },
          { title: '累计补贴支出', dataIndex: 'total_subsidy', width: 130, render: amountText },
          {
            title: '当前待结算余额', dataIndex: 'balance', width: 150,
            render: (v: any) => <strong>{amountText(v)}</strong>,
          },
          { title: '更新时间', dataIndex: 'updated_at', width: 180 },
        ]}
      />
    </div>
  );
};

const WithdrawalTab: React.FC = () => {
  const [status, setStatus] = useState<number | undefined>(undefined);
  const [reloadToken, setReloadToken] = useState(0);
  const [auditing, setAuditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/distribution/withdrawals/', query),
    clean({ status }),
    reloadToken,
  );

  const audit = async (approved: boolean) => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/distribution/withdrawals/${auditing.id}/audit/`, {
        approved,
        remark: values.remark || '',
      });
      message.success(approved ? '提现已通过' : '提现已拒绝');
      setAuditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '审核失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          placeholder="审核状态"
          style={{ width: 140 }}
          value={status}
          onChange={setStatus}
          options={Object.entries(WITHDRAW_STATUS).map(([value, item]) => ({ value: Number(value), label: item.text }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1600 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '用户', dataIndex: 'username', width: 150 },
          { title: '申请金额', dataIndex: 'amount', width: 110, render: amountText },
          { title: '手续费', dataIndex: 'fee', width: 100, render: amountText },
          { title: '到账金额', dataIndex: 'net_amount', width: 110, render: amountText },
          { title: '方式', dataIndex: 'method_display', width: 100 },
          { title: '姓名', dataIndex: 'real_name', width: 100 },
          {
            title: '收款信息', key: 'payee', width: 240,
            render: (_: any, row: any) => (
              row.method === 'bank' ? `${row.bank_name || '-'} ${row.bank_account || ''}` : row.alipay_account || '-'
            ),
          },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: number) => (
              <Tag color={WITHDRAW_STATUS[v]?.color}>{WITHDRAW_STATUS[v]?.text || v}</Tag>
            ),
          },
          { title: '申请备注', dataIndex: 'remark', width: 160, ellipsis: true },
          { title: '审核备注', dataIndex: 'audit_remark', width: 160, ellipsis: true },
          { title: '审核人', dataIndex: 'audit_by_name', width: 110 },
          { title: '申请时间', dataIndex: 'created_at', width: 170 },
          {
            title: '操作', key: 'action', width: 90,
            render: (_: any, row: any) => (
              row.status === 0 ? (
                <Button type="link" size="small" onClick={() => { setAuditing(row); form.resetFields(); }}>审核</Button>
              ) : <span style={{ color: '#8c8c8c' }}>已处理</span>
            ),
          },
        ]}
      />
      <Modal
        title={`提现审核 - ${auditing?.username || ''}`}
        open={!!auditing}
        onCancel={() => setAuditing(null)}
        footer={[
          <Button key="cancel" onClick={() => setAuditing(null)}>取消</Button>,
          <Button key="reject" danger onClick={() => audit(false)}>拒绝</Button>,
          <Button key="approve" type="primary" onClick={() => audit(true)}>通过</Button>,
        ]}
        destroyOnClose
      >
        <p>申请金额：{amountText(auditing?.amount)}，到账金额：{amountText(auditing?.net_amount)}</p>
        <Form form={form} layout="vertical">
          <Form.Item name="remark" label="审核备注"><Input.TextArea rows={3} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const DistributionTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const rules = usePagedList(
    (query) => apiClient.get('/distribution/rules/', query),
    {},
    reloadToken,
  );
  const relations = usePagedList(
    (query) => apiClient.get('/distribution/relations/', query),
    {},
    reloadToken,
  );
  const logs = usePagedList(
    (query) => apiClient.get('/distribution/logs/', query),
    {},
    reloadToken,
  );

  const ruleColumns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '事业部', dataIndex: 'division_uid', width: 90 },
    { title: '对象类型', dataIndex: 'target_type', width: 90 },
    { title: '对象 ID', dataIndex: 'target_id', width: 90 },
    { title: '商品', dataIndex: 'product_title', render: (v: string) => v || '全部商品' },
    { title: '每桶佣金', dataIndex: 'brokerage_per_bucket', width: 100 },
    { title: '新购每桶', dataIndex: 'brokerage_new', width: 100 },
    { title: '复购每桶', dataIndex: 'brokerage_repeat', width: 100 },
    {
      title: '状态', dataIndex: 'status', width: 80,
      render: (v: number) => <Tag color={v === 1 ? 'green' : 'default'}>{v === 1 ? '启用' : '停用'}</Tag>,
    },
  ];
  const relationColumns = [
    { title: '用户', dataIndex: 'username', width: 150 },
    { title: '推广人', dataIndex: 'spreader_username', width: 150 },
    { title: '来源', dataIndex: 'source' },
    { title: '绑定时间', dataIndex: 'bound_at', width: 180 },
  ];
  const logColumns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户', dataIndex: 'username', width: 130 },
    { title: '标题', dataIndex: 'title', width: 160 },
    { title: '金额', dataIndex: 'number', width: 100 },
    { title: '余额', dataIndex: 'balance', width: 100 },
    { title: '收支', dataIndex: 'pm', width: 70 },
    { title: '订单号', dataIndex: 'order_sn', width: 150 },
    { title: '创建时间', dataIndex: 'created_at', width: 180 },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Tabs
        items={[
          {
            key: 'rules', label: '分佣规则',
            children: (
              <Table
                size="middle" rowKey="id" loading={rules.loading}
                columns={ruleColumns} dataSource={rules.rows} scroll={{ x: 1100 }}
                pagination={{ current: rules.page, pageSize: 20, total: rules.total, onChange: rules.setPage }}
              />
            ),
          },
          {
            key: 'relations', label: '推广关系',
            children: (
              <Table
                size="middle" rowKey="id" loading={relations.loading}
                columns={relationColumns} dataSource={relations.rows}
                pagination={{ current: relations.page, pageSize: 20, total: relations.total, onChange: relations.setPage }}
              />
            ),
          },
          {
            key: 'logs', label: '佣金流水',
            children: (
              <Table
                size="middle" rowKey="id" loading={logs.loading}
                columns={logColumns} dataSource={logs.rows} scroll={{ x: 1100 }}
                pagination={{ current: logs.page, pageSize: 20, total: logs.total, onChange: logs.setPage }}
              />
            ),
          },
        ]}
      />
    </div>
  );
};

const WaterFinance: React.FC = () => (
  <Card title="储值与分账" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'faces', label: '储值卡面', children: <FacesTab /> },
        { key: 'batches', label: '储值卡批次', children: <BatchesTab /> },
        { key: 'cards', label: '储值卡', children: <CardsTab /> },
        { key: 'accounts', label: '分账账户', children: <AccountsTab /> },
        { key: 'rules', label: '分账规则', children: <SplitRulesTab /> },
        { key: 'orders', label: '分账订单', children: <SplitOrdersTab /> },
        { key: 'records', label: '分账明细', children: <SplitRecordsTab /> },
        { key: 'refunds', label: '退款分叉', children: <RefundTab /> },
        { key: 'balances', label: '分账余额', children: <BalanceTab /> },
        { key: 'withdrawals', label: '提现审核', children: <WithdrawalTab /> },
        { key: 'distribution', label: '分销佣金', children: <DistributionTab /> },
      ]}
    />
  </Card>
);

export default WaterFinance;