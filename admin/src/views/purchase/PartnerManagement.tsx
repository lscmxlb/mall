import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space, Switch, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { partnerApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const TYPE_OPTIONS = [
  { value: 'supplier', label: '供应商' },
  { value: 'customer', label: '客户' },
  { value: 'both', label: '既供又客' },
];

const PartnerManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ type?: string; is_active?: string; q?: string }>({ type: 'supplier' });
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.type) params.type = f.type;
      if (f.is_active !== undefined) params.is_active = f.is_active;
      if (f.q) params.q = f.q;
      const res = await partnerApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(1); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editing) {
        await partnerApi.update(editing.id, values);
        message.success('往来单位已更新');
      } else {
        await partnerApi.create(values);
        message.success('往来单位已创建');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const handleDelete = async (record: any) => {
    try {
      await partnerApi.delete(record.id);
      message.success('已删除');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const columns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 140 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '类型', dataIndex: 'type_display', key: 'type_display', render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '联系人', dataIndex: 'contact_person', key: 'contact_person', render: (v: string) => v || '-' },
    { title: '联系电话', dataIndex: 'phone', key: 'phone', render: (v: string) => v || '-' },
    { title: '账期(天)', dataIndex: 'credit_days', key: 'credit_days' },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active',
      render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Space>
          <Permission required="partners:partner:update">
            <Button
              type="link"
              icon={<EditOutlined />}
              onClick={() => {
                setEditing(record);
                form.setFieldsValue(record);
                setModalVisible(true);
              }}
            >
              编辑
            </Button>
          </Permission>
          <Permission required="partners:partner:delete">
            <Popconfirm title={`删除「${record.name}」？`} onConfirm={() => handleDelete(record)}>
              <Button type="link" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>供应商管理</h2>
        <Permission required="partners:partner:create">
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}
          >
            新增往来单位
          </Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 140 }}
          placeholder="类型"
          allowClear
          value={filters.type}
          onChange={(v) => setFilters({ ...filters, type: v })}
        >
          {TYPE_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
        </Select>
        <Select
          style={{ width: 120 }}
          placeholder="状态"
          allowClear
          value={filters.is_active}
          onChange={(v) => setFilters({ ...filters, is_active: v })}
        >
          <Option value="true">启用</Option>
          <Option value="false">停用</Option>
        </Select>
        <Input
          style={{ width: 220 }}
          placeholder="名称 / 编码 / 联系人"
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          onPressEnter={() => fetchData(1)}
        />
        <Button type="primary" onClick={() => fetchData(1)}>查询</Button>
        <Button icon={<ReloadOutlined />} onClick={() => { const f = { type: 'supplier' }; setFilters(f); fetchData(1, f); }}>重置</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Modal
        title={editing ? '编辑往来单位' : '新增往来单位'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={640}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="type" label="类型" initialValue="supplier" rules={[{ required: true }]}>
            <Select>
              {TYPE_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input />
          </Form.Item>
          {editing && (
            <Form.Item label="编码（自动生成）">
              <Input value={editing.code} disabled />
            </Form.Item>
          )}
          <Form.Item name="tax_no" label="税号">
            <Input />
          </Form.Item>
          <Space size="large" style={{ display: 'flex' }}>
            <Form.Item name="contact_person" label="联系人">
              <Input style={{ width: 200 }} />
            </Form.Item>
            <Form.Item name="phone" label="联系电话">
              <Input style={{ width: 200 }} />
            </Form.Item>
            <Form.Item name="credit_days" label="账期(天)" initialValue={30}>
              <InputNumber min={0} style={{ width: 120 }} />
            </Form.Item>
          </Space>
          <Form.Item name="address" label="地址">
            <Input />
          </Form.Item>
          <Space size="large" style={{ display: 'flex' }}>
            <Form.Item name="bank_name" label="开户行">
              <Input style={{ width: 260 }} />
            </Form.Item>
            <Form.Item name="bank_account" label="银行账号">
              <Input style={{ width: 260 }} />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue={true}>
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default PartnerManagement;
