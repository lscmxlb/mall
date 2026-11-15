import React, { useEffect, useMemo, useState } from 'react';
import { Button, Card, Form, Input, Modal, Popconfirm, Select, Space, Switch, Table, Tag, message } from 'antd';
import { DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined, SettingOutlined } from '@ant-design/icons';
import { accountingApi, currencyApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface SchemaRow {
  id: number;
  name: string;
  standard: string;
  currency: number;
  currency_code: string;
  costing_method: string;
  costing_method_display: string;
  is_default: boolean;
  is_active: boolean;
  default_count: number;
}

interface AccountOption {
  id: number;
  code: string;
  name: string;
  is_summary: boolean;
  is_active: boolean;
}

interface DefaultRow {
  id: number;
  key: string;
  key_display: string;
  account: number;
  account_code: string;
  account_name: string;
}

const COSTING_METHODS = [
  { label: '移动加权平均', value: 'moving_average' },
  { label: '先进先出', value: 'fifo' },
  { label: '标准成本', value: 'standard' },
];

const DEFAULT_KEYS: { key: string; label: string }[] = [
  { key: 'inventory', label: '库存商品' },
  { key: 'grir', label: '应付暂估（GRIR）' },
  { key: 'payable', label: '应付账款' },
  { key: 'prepaid', label: '预付账款' },
  { key: 'receivable', label: '应收账款' },
  { key: 'revenue', label: '主营业务收入' },
  { key: 'cogs', label: '主营业务成本' },
  { key: 'tax_input', label: '应交税费—进项税额' },
  { key: 'tax_output', label: '应交税费—销项税额' },
  { key: 'tax_payable', label: '应交税费—未交增值税' },
  { key: 'cash', label: '库存现金' },
  { key: 'bank', label: '银行存款' },
  { key: 'suspense', label: '暂记科目' },
  { key: 'fx_gain_loss', label: '汇兑损益' },
  { key: 'retained_earnings', label: '利润分配—未分配利润' },
  { key: 'current_year_profit', label: '本年利润' },
  { key: 'production_wip', label: '生产成本—基本生产成本' },
  { key: 'inventory_adjustment', label: '待处理财产损溢' },
  { key: 'rounding', label: '尾差调整' },
  { key: 'discount', label: '现金折扣' },
];

const AcctSchemaManagement: React.FC = () => {
  const [rows, setRows] = useState<SchemaRow[]>([]);
  const [accounts, setAccounts] = useState<AccountOption[]>([]);
  const [currencies, setCurrencies] = useState<{ id: number; code: string; name: string }[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<SchemaRow | null>(null);
  const [form] = Form.useForm();

  const [defaultsSchema, setDefaultsSchema] = useState<SchemaRow | null>(null);
  const [defaults, setDefaults] = useState<Record<string, number | undefined>>({});
  const [defaultsLoading, setDefaultsLoading] = useState(false);

  const accountOptions = useMemo(
    () => accounts
      .filter((row) => !row.is_summary && row.is_active)
      .map((row) => ({ label: `${row.code} ${row.name}`, value: row.id })),
    [accounts],
  );

  const fetchRows = async () => {
    setLoading(true);
    try {
      const [schemaRes, accountRes, currencyRes]: any = await Promise.all([
        accountingApi.schemas(),
        accountingApi.accounts(),
        currencyApi.list(),
      ]);
      setRows(schemaRes.data?.results || []);
      setAccounts(accountRes.data?.results || []);
      setCurrencies(currencyRes.data?.results || []);
    } catch {
      message.error('获取会计方案失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRows();
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ standard: 'cas2024', costing_method: 'moving_average', is_default: false, is_active: true });
    setModalOpen(true);
  };

  const openEdit = (record: SchemaRow) => {
    setEditing(record);
    form.setFieldsValue(record);
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    try {
      if (editing) {
        await accountingApi.updateSchema(editing.id, values);
        message.success('会计方案已更新');
      } else {
        await accountingApi.createSchema(values);
        message.success('会计方案已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleDelete = async (record: SchemaRow) => {
    try {
      await accountingApi.deleteSchema(record.id);
      message.success('会计方案已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const openDefaults = async (record: SchemaRow) => {
    setDefaultsSchema(record);
    setDefaultsLoading(true);
    try {
      const res: any = await accountingApi.schemaDefaults(record.id);
      const next: Record<string, number | undefined> = {};
      (res.data?.results || []).forEach((row: DefaultRow) => { next[row.key] = row.account; });
      setDefaults(next);
    } catch (e: any) {
      message.error(e.message || '获取默认科目失败');
    } finally {
      setDefaultsLoading(false);
    }
  };

  const saveDefaults = async () => {
    if (!defaultsSchema) return;
    const payload: Record<string, number> = {};
    Object.entries(defaults).forEach(([key, value]) => {
      if (value) payload[key] = value;
    });
    try {
      await accountingApi.saveSchemaDefaults(defaultsSchema.id, payload);
      message.success('默认科目已保存');
      setDefaultsSchema(null);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const columns = [
    { title: '方案名称', dataIndex: 'name', key: 'name' },
    { title: '会计准则', dataIndex: 'standard', key: 'standard', width: 110 },
    { title: '本位币', dataIndex: 'currency_code', key: 'currency_code', width: 100 },
    { title: '成本方法', dataIndex: 'costing_method_display', key: 'costing_method_display', width: 130 },
    {
      title: '主账套',
      dataIndex: 'is_default',
      key: 'is_default',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="gold">主账套</Tag> : '-'),
    },
    {
      title: '默认科目',
      dataIndex: 'default_count',
      key: 'default_count',
      width: 100,
      render: (v: number) => `${v} 项`,
    },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 80,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>),
    },
    {
      title: '操作',
      key: 'action',
      width: 260,
      render: (_: any, record: SchemaRow) => (
        <Space>
          <Permission required="accounting:schema:view">
            <Button size="small" icon={<SettingOutlined />} onClick={() => openDefaults(record)}>默认科目</Button>
          </Permission>
          <Permission required="accounting:schema:update">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="accounting:schema:delete">
            <Popconfirm title="确认删除该会计方案？" onConfirm={() => handleDelete(record)}>
              <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const defaultsColumns = [
    { title: '科目用途', dataIndex: 'label', key: 'label', width: 240 },
    {
      title: '默认科目',
      key: 'account',
      render: (_: any, record: { key: string; label: string }) => (
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          style={{ width: '100%' }}
          placeholder="未设置"
          options={accountOptions}
          value={defaults[record.key]}
          onChange={(value) => setDefaults((prev) => ({ ...prev, [record.key]: value }))}
        />
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}>会计方案</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="accounting:schema:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建方案</Button>
          </Permission>
        </Space>
      </div>

      <Card>
        <Table rowKey="id" columns={columns} dataSource={rows} loading={loading} pagination={false} />
      </Card>

      <Modal
        title={editing ? '编辑会计方案' : '新建会计方案'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="name" label="方案名称" rules={[{ required: true, message: '请输入方案名称' }]}>
            <Input placeholder="如 主账套" />
          </Form.Item>
          <Form.Item name="currency" label="本位币" rules={[{ required: true, message: '请选择本位币' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={currencies.map((row) => ({ label: `${row.code} ${row.name}`, value: row.id }))}
            />
          </Form.Item>
          <Form.Item name="standard" label="会计准则">
            <Input />
          </Form.Item>
          <Form.Item name="costing_method" label="成本方法">
            <Select options={COSTING_METHODS} />
          </Form.Item>
          <Form.Item name="is_default" label="主账套" valuePropName="checked" extra="切换主账套会自动取消原主账套">
            <Switch />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`默认科目 - ${defaultsSchema?.name || ''}`}
        open={!!defaultsSchema}
        onCancel={() => setDefaultsSchema(null)}
        onOk={saveDefaults}
        okText="保存"
        width={640}
        destroyOnClose
      >
        <Table
          rowKey="key"
          columns={defaultsColumns}
          dataSource={DEFAULT_KEYS}
          loading={defaultsLoading}
          pagination={false}
          size="small"
        />
      </Modal>
    </div>
  );
};

export default AcctSchemaManagement;
