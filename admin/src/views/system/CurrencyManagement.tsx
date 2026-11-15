import React, { useEffect, useState } from 'react';
import { Button, Card, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch, Table, Tag, message } from 'antd';
import { DeleteOutlined, DollarOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { currencyApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface CurrencyRow {
  id: number;
  code: string;
  name: string;
  symbol: string;
  precision: number;
  is_base: boolean;
  is_active: boolean;
}

interface RateRow {
  id: number;
  from_currency: number;
  from_currency_code: string;
  to_currency: number;
  to_currency_code: string;
  rate_date: string;
  rate_type: string;
  rate_type_display: string;
  multiply: string;
  divide: string;
}

const RATE_TYPES = [
  { label: '即期汇率', value: 'spot' },
  { label: '公司汇率', value: 'company' },
  { label: '平均汇率', value: 'average' },
];

const CurrencyManagement: React.FC = () => {
  const [rows, setRows] = useState<CurrencyRow[]>([]);
  const [rates, setRates] = useState<RateRow[]>([]);
  const [baseCode, setBaseCode] = useState('CNY');
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<CurrencyRow | null>(null);
  const [form] = Form.useForm();

  const [rateModalOpen, setRateModalOpen] = useState(false);
  const [rateForm] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const [curRes, rateRes]: any = await Promise.all([currencyApi.list(), currencyApi.rates()]);
      setRows(curRes.data?.results || []);
      setBaseCode(curRes.data?.base_code || 'CNY');
      setRates(rateRes.data?.results || []);
    } catch {
      message.error('获取币种汇率失败');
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
    form.setFieldsValue({ precision: 2, is_base: false, is_active: true });
    setModalOpen(true);
  };

  const openEdit = (record: CurrencyRow) => {
    setEditing(record);
    form.setFieldsValue(record);
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    try {
      if (editing) {
        await currencyApi.update(editing.id, values);
        message.success('币种已更新');
      } else {
        await currencyApi.create(values);
        message.success('币种已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleDelete = async (record: CurrencyRow) => {
    try {
      await currencyApi.delete(record.id);
      message.success('币种已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const handleRateSubmit = async (values: any) => {
    const payload = {
      ...values,
      rate_date: values.rate_date ? values.rate_date.format('YYYY-MM-DD') : undefined,
    };
    try {
      await currencyApi.createRate(payload);
      message.success('汇率已创建');
      setRateModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleRateDelete = async (record: RateRow) => {
    try {
      await currencyApi.deleteRate(record.id);
      message.success('汇率已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const currencyOptions = rows.map((row) => ({ label: `${row.code} ${row.name}`, value: row.id }));

  const columns = [
    { title: 'ISO 代码', dataIndex: 'code', key: 'code', width: 100, render: (v: string) => <Tag>{v}</Tag> },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '符号', dataIndex: 'symbol', key: 'symbol', width: 80 },
    { title: '金额精度', dataIndex: 'precision', key: 'precision', width: 100 },
    {
      title: '本位币',
      dataIndex: 'is_base',
      key: 'is_base',
      width: 100,
      render: (v: boolean, record: CurrencyRow) =>
        (v || record.code === baseCode ? <Tag color="blue">本位币</Tag> : '-'),
    },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>),
    },
    {
      title: '操作',
      key: 'action',
      width: 180,
      render: (_: any, record: CurrencyRow) => (
        <Space>
          <Permission required="settings:currency:update">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="settings:currency:delete">
            <Popconfirm title="确认删除该币种？" onConfirm={() => handleDelete(record)} disabled={record.is_base}>
              <Button size="small" danger icon={<DeleteOutlined />} disabled={record.is_base}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const rateColumns = [
    { title: '源币种', dataIndex: 'from_currency_code', key: 'from_currency_code' },
    { title: '目标币种', dataIndex: 'to_currency_code', key: 'to_currency_code' },
    { title: '生效日期', dataIndex: 'rate_date', key: 'rate_date', width: 120 },
    { title: '类型', dataIndex: 'rate_type_display', key: 'rate_type_display', width: 110 },
    { title: '乘率', dataIndex: 'multiply', key: 'multiply' },
    { title: '除率', dataIndex: 'divide', key: 'divide' },
    {
      title: '操作',
      key: 'action',
      width: 100,
      render: (_: any, record: RateRow) => (
        <Permission required="settings:currency:delete">
          <Popconfirm title="确认删除该汇率？" onConfirm={() => handleRateDelete(record)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Permission>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><DollarOutlined /> 币种汇率</h2>
        <Space>
          <Tag color="blue">本位币：{baseCode}</Tag>
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="settings:currency:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建币种</Button>
          </Permission>
        </Space>
      </div>

      <Card title="币种" style={{ marginBottom: 16 }}>
        <Table rowKey="id" columns={columns} dataSource={rows} loading={loading} pagination={false} />
      </Card>

      <Card
        title="汇率（按生效日期取最新，可反向折算）"
        extra={(
          <Permission required="settings:currency:create">
            <Button icon={<PlusOutlined />} onClick={() => {
              rateForm.resetFields();
              rateForm.setFieldsValue({ rate_type: 'spot', multiply: 1, divide: 1 });
              setRateModalOpen(true);
            }}>
              新增汇率
            </Button>
          </Permission>
        )}
      >
        <Table rowKey="id" columns={rateColumns} dataSource={rates} loading={loading} pagination={false} />
      </Card>

      <Modal
        title={editing ? '编辑币种' : '新建币种'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            name="code"
            label="ISO 代码"
            rules={[
              { required: true, message: '请输入 ISO 代码' },
              { pattern: /^[A-Za-z]{3}$/, message: '3 位字母，如 CNY / USD' },
            ]}
          >
            <Input placeholder="如 USD" disabled={!!editing} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="如 美元" />
          </Form.Item>
          <Form.Item name="symbol" label="符号">
            <Input placeholder="如 $" />
          </Form.Item>
          <Form.Item name="precision" label="金额精度">
            <InputNumber min={0} max={6} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_base" label="设为本位币" valuePropName="checked">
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
        title="新增汇率"
        open={rateModalOpen}
        onCancel={() => setRateModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={rateForm} layout="vertical" onFinish={handleRateSubmit}>
          <Form.Item name="from_currency" label="源币种" rules={[{ required: true, message: '请选择源币种' }]}>
            <Select options={currencyOptions} placeholder="选择源币种" />
          </Form.Item>
          <Form.Item name="to_currency" label="目标币种" rules={[{ required: true, message: '请选择目标币种' }]}>
            <Select options={currencyOptions} placeholder="选择目标币种" />
          </Form.Item>
          <Form.Item name="rate_date" label="生效日期" rules={[{ required: true, message: '请选择生效日期' }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="rate_type" label="汇率类型">
            <Select options={RATE_TYPES} />
          </Form.Item>
          <Form.Item
            name="multiply"
            label="乘率"
            extra="目标金额 = 源金额 × 乘率 ÷ 除率，如 1 USD = 7.1 CNY → 乘率 7.1、除率 1"
          >
            <InputNumber min={0.00000001} precision={8} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="divide" label="除率">
            <InputNumber min={0.00000001} precision={8} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CurrencyManagement;
