import React, { useEffect, useState } from 'react';
import { Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch, Table, Tag, message } from 'antd';
import { DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined, SwapOutlined } from '@ant-design/icons';
import { uomApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface UomRow {
  id: number;
  name: string;
  symbol: string;
  precision: number;
  is_base: boolean;
  is_active: boolean;
}

interface ConversionRow {
  id: number;
  from_uom: number;
  from_uom_symbol: string;
  from_uom_name: string;
  to_uom: number;
  to_uom_symbol: string;
  to_uom_name: string;
  multiply: string;
  divide: string;
}

const UomManagement: React.FC = () => {
  const [rows, setRows] = useState<UomRow[]>([]);
  const [conversions, setConversions] = useState<ConversionRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<UomRow | null>(null);
  const [form] = Form.useForm();

  const [convModalOpen, setConvModalOpen] = useState(false);
  const [convForm] = Form.useForm();

  const fetchRows = async () => {
    setLoading(true);
    try {
      const [uomRes, convRes]: any = await Promise.all([uomApi.list(), uomApi.conversions()]);
      setRows(uomRes.data?.results || []);
      setConversions(convRes.data?.results || []);
    } catch {
      message.error('获取计量单位失败');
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
    form.setFieldsValue({ precision: 0, is_base: false, is_active: true });
    setModalOpen(true);
  };

  const openEdit = (record: UomRow) => {
    setEditing(record);
    form.setFieldsValue(record);
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    try {
      if (editing) {
        await uomApi.update(editing.id, values);
        message.success('计量单位已更新');
      } else {
        await uomApi.create(values);
        message.success('计量单位已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleDelete = async (record: UomRow) => {
    try {
      await uomApi.delete(record.id);
      message.success('计量单位已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const handleConvSubmit = async (values: any) => {
    try {
      await uomApi.createConversion(values);
      message.success('单位换算已创建');
      setConvModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleConvDelete = async (record: ConversionRow) => {
    try {
      await uomApi.deleteConversion(record.id);
      message.success('单位换算已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const uomOptions = rows.map((row) => ({ label: `${row.name}（${row.symbol}）`, value: row.id }));

  const columns = [
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '符号', dataIndex: 'symbol', key: 'symbol', width: 110, render: (v: string) => <Tag>{v}</Tag> },
    { title: '数量精度', dataIndex: 'precision', key: 'precision', width: 100 },
    {
      title: '基准单位',
      dataIndex: 'is_base',
      key: 'is_base',
      width: 110,
      render: (v: boolean) => (v ? <Tag color="blue">基准</Tag> : '-'),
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
      render: (_: any, record: UomRow) => (
        <Space>
          <Permission required="settings:uom:update">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="settings:uom:delete">
            <Popconfirm title="确认删除该计量单位？" onConfirm={() => handleDelete(record)}>
              <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const convColumns = [
    { title: '源单位', dataIndex: 'from_uom_symbol', key: 'from_uom_symbol' },
    { title: '目标单位', dataIndex: 'to_uom_symbol', key: 'to_uom_symbol' },
    { title: '乘率', dataIndex: 'multiply', key: 'multiply' },
    { title: '除率', dataIndex: 'divide', key: 'divide' },
    {
      title: '操作',
      key: 'action',
      width: 100,
      render: (_: any, record: ConversionRow) => (
        <Permission required="settings:uom:delete">
          <Popconfirm title="确认删除该换算关系？" onConfirm={() => handleConvDelete(record)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Permission>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><SwapOutlined /> 计量单位</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="settings:uom:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建单位</Button>
          </Permission>
        </Space>
      </div>

      <Card title="单位列表" style={{ marginBottom: 16 }}>
        <Table rowKey="id" columns={columns} dataSource={rows} loading={loading} pagination={false} />
      </Card>

      <Card
        title="单位换算"
        extra={(
          <Permission required="settings:uom:create">
            <Button icon={<PlusOutlined />} onClick={() => { convForm.resetFields(); convForm.setFieldsValue({ multiply: 1, divide: 1 }); setConvModalOpen(true); }}>
              新增换算
            </Button>
          </Permission>
        )}
      >
        <Table rowKey="id" columns={convColumns} dataSource={conversions} loading={loading} pagination={false} />
      </Card>

      <Modal
        title={editing ? '编辑计量单位' : '新建计量单位'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="如 箱" />
          </Form.Item>
          <Form.Item name="symbol" label="符号" rules={[{ required: true, message: '请输入符号' }]}>
            <Input placeholder="如 box" />
          </Form.Item>
          <Form.Item name="precision" label="数量精度" extra="显示小数位；基准数量仍按整数入库">
            <InputNumber min={0} max={6} precision={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_base" label="基准单位" valuePropName="checked">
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
        title="新增单位换算"
        open={convModalOpen}
        onCancel={() => setConvModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={convForm} layout="vertical" onFinish={handleConvSubmit}>
          <Form.Item name="from_uom" label="源单位" rules={[{ required: true, message: '请选择源单位' }]}>
            <Select options={uomOptions} placeholder="选择源单位" />
          </Form.Item>
          <Form.Item name="to_uom" label="目标单位" rules={[{ required: true, message: '请选择目标单位' }]}>
            <Select options={uomOptions} placeholder="选择目标单位" />
          </Form.Item>
          <Form.Item
            name="multiply"
            label="乘率"
            extra="目标数量 = 源数量 × 乘率 ÷ 除率，如 1 箱 = 12 件 → 乘率 12、除率 1"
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

export default UomManagement;
