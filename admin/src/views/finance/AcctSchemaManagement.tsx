import React, { useEffect, useMemo, useState } from 'react';
import { Button, Card, Form, Input, Modal, Popconfirm, Select, Space, Switch, Table, Tag, message } from 'antd';
import { DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined, SettingOutlined, ThunderboltOutlined } from '@ant-design/icons';
import { accountingApi, currencyApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface SchemaRow {
  id: number;
  name: string;
  standard: string;
  standard_display: string;
  purpose: string;
  purpose_display: string;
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
  standard: string;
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

const STANDARDS = [
  { label: '企业会计准则（2024）', value: 'cas2024' },
  { label: '小企业会计准则', value: 'small_business' },
];

const PURPOSES = [
  { label: '主账套（业务账）', value: 'primary' },
  { label: '税务账套', value: 'tax' },
  { label: '管理账套', value: 'management' },
];

const DEFAULT_KEYS: { key: string; label: string }[] = [
  { key: 'inventory', label: '库存商品' },
  { key: 'grir', label: '应付暂估（GRIR）' },
  { key: 'payable', label: '应付账款' },
  { key: 'prepaid', label: '预付账款' },
  { key: 'advance_received', label: '预收款项（合同负债）' },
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
  { key: 'labor_cost', label: '劳务成本 / 职工薪酬' },
  { key: 'inventory_adjustment', label: '待处理财产损溢' },
  { key: 'rounding', label: '尾差调整' },
  { key: 'discount', label: '现金折扣' },
  { key: 'price_variance', label: '材料成本差异' },
  { key: 'project_cost', label: '项目成本' },
  { key: 'fixed_asset', label: '固定资产' },
  { key: 'accumulated_depreciation', label: '累计折旧' },
  { key: 'depreciation_expense', label: '折旧费用' },
  { key: 'disposal_gain_loss', label: '资产处置损益' },
  { key: 'salary_expense', label: '工资费用' },
  { key: 'freight_expense', label: '运费' },
];

const AcctSchemaManagement: React.FC = () => {
  const [rows, setRows] = useState<SchemaRow[]>([]);
  const [accounts, setAccounts] = useState<AccountOption[]>([]);
  const [currencies, setCurrencies] = useState<{ id: number; code: string; name: string }[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<SchemaRow | null>(null);
  const [form] = Form.useForm();
  const purposeValue: string = Form.useWatch('purpose', form) || 'primary';

  const [defaultsSchema, setDefaultsSchema] = useState<SchemaRow | null>(null);
  const [defaults, setDefaults] = useState<Record<string, number | undefined>>({});
  const [defaultsLoading, setDefaultsLoading] = useState(false);

  const accountOptions = useMemo(
    () => accounts
      .filter((row) => !row.is_summary && row.is_active
        && (!defaultsSchema || row.standard === defaultsSchema.standard))
      .map((row) => ({ label: `${row.code} ${row.name}`, value: row.id })),
    [accounts, defaultsSchema],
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
    form.setFieldsValue({
      standard: 'cas2024',
      purpose: 'primary',
      costing_method: 'moving_average',
      is_default: false,
      is_active: true,
    });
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

  const handleBootstrap = async (record: SchemaRow) => {
    try {
      const res: any = await accountingApi.bootstrapSchema(record.id);
      const data = res.data || {};
      message.success(
        `已应用准则：新增科目 ${data.accounts_created ?? 0}，默认科目 ${data.defaults_applied ?? 0} 项`,
      );
      if (data.missing?.length) {
        message.warning(`缺少科目映射：${data.missing.join('、')}`);
      }
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '应用准则失败');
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
    {
      title: '用途',
      dataIndex: 'purpose',
      key: 'purpose',
      width: 130,
      render: (v: string, record: SchemaRow) => {
        if (v === 'tax') return <Tag color="blue">{record.purpose_display}</Tag>;
        if (v === 'management') return <Tag color="purple">{record.purpose_display}</Tag>;
        return <Tag color="gold">{record.purpose_display}</Tag>;
      },
    },
    {
      title: '会计准则',
      dataIndex: 'standard_display',
      key: 'standard_display',
      width: 160,
    },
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
      width: 380,
      render: (_: any, record: SchemaRow) => (
        <Space wrap>
          <Permission required="accounting:schema:update">
            <Popconfirm
              title="按账套准则落位科目表并覆盖默认科目映射？"
              description="已存在的默认科目会被准则标准值覆盖"
              onConfirm={() => handleBootstrap(record)}
            >
              <Button size="small" icon={<ThunderboltOutlined />}>应用准则</Button>
            </Popconfirm>
          </Permission>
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
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
          onValuesChange={(changed) => {
            if (changed.purpose && changed.purpose !== 'primary') {
              form.setFieldValue('is_default', false);
            }
          }}
        >
          <Form.Item name="name" label="方案名称" rules={[{ required: true, message: '请输入方案名称' }]}>
            <Input placeholder="如 主账套" />
          </Form.Item>
          <Form.Item name="purpose" label="账套用途" extra="业务单据只过账到主账套；税务/管理账套使用复制凭证与调整分录">
            <Select options={PURPOSES} />
          </Form.Item>
          <Form.Item name="currency" label="本位币" rules={[{ required: true, message: '请选择本位币' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={currencies.map((row) => ({ label: `${row.code} ${row.name}`, value: row.id }))}
            />
          </Form.Item>
          <Form.Item
            name="standard"
            label="会计准则"
            extra="保存后点击列表「应用准则」落位科目表与默认科目"
          >
            <Select options={STANDARDS} />
          </Form.Item>
          <Form.Item name="costing_method" label="成本方法">
            <Select options={COSTING_METHODS} />
          </Form.Item>
          <Form.Item
            name="is_default"
            label="主账套"
            valuePropName="checked"
            extra={purposeValue !== 'primary'
              ? '税务/管理账套不能设为主账套'
              : '切换主账套会自动取消原主账套'}
          >
            <Switch disabled={purposeValue !== 'primary'} />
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
