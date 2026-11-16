import React, { useEffect, useState } from 'react';
import {
  Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch,
  Table, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { projectExpenseTypeApi } from '../../services/api';

const UNIT_OPTIONS = [
  { label: '小时', value: 'hour' },
  { label: '天', value: 'day' },
  { label: '次/件', value: 'piece' },
];

const ExpenseTypeManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [onlyActive, setOnlyActive] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const load = async (p = 1, q = keyword, active = onlyActive) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      if (active) params.is_active = 'true';
      const res = await projectExpenseTypeApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载费用类型失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ unit: 'hour', default_rate: 0, is_billable: true, is_active: true });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      unit: record.unit,
      default_rate: Number(record.default_rate || 0),
      is_billable: record.is_billable,
      is_active: record.is_active,
      note: record.note,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      ...values,
      default_rate: values.default_rate || 0,
    };
    try {
      if (editing) {
        await projectExpenseTypeApi.update(editing.id, payload);
        message.success('费用类型已更新');
      } else {
        await projectExpenseTypeApi.create(payload);
        message.success('费用类型已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await projectExpenseTypeApi.remove(record.id);
      message.success('费用类型已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>费用类型</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            工时费用登记时按费用类型带出默认费率；可标记是否可向客户计费
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="project:expensetype:manage">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增费用类型</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索编码/名称"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <span>
          仅启用
          <Switch
            size="small"
            style={{ marginLeft: 8 }}
            checked={onlyActive}
            onChange={(v) => { setOnlyActive(v); load(1, keyword, v); }}
          />
        </span>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '编码', dataIndex: 'code', width: 130 },
          { title: '名称', dataIndex: 'name', width: 180 },
          { title: '计量单位', dataIndex: 'unit_display', width: 100 },
          { title: '默认费率', dataIndex: 'default_rate', width: 120, render: (v: any) => money(v) },
          {
            title: '可计费', dataIndex: 'is_billable', width: 90,
            render: (v: boolean) => (v ? <Tag color="blue">是</Tag> : <Tag>否</Tag>),
          },
          {
            title: '状态', dataIndex: 'is_active', width: 90,
            render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>),
          },
          { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 160,
            render: (_: any, record: any) => (
              <Permission required="project:expensetype:manage">
                <Space size={0}>
                  <Button type="link" size="small" onClick={() => openEdit(record)}>编辑</Button>
                  <Popconfirm title="删除该费用类型？" onConfirm={() => doRemove(record)}>
                    <Button type="link" size="small" danger>删除</Button>
                  </Popconfirm>
                </Space>
              </Permission>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? '编辑费用类型' : '新增费用类型'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item
              name="code"
              label="编码"
              rules={[{ required: true, message: '请填写编码' }]}
            >
              <Input disabled={!!editing} placeholder="如 LABOR" />
            </Form.Item>
            <Form.Item
              name="name"
              label="名称"
              rules={[{ required: true, message: '请填写名称' }]}
            >
              <Input placeholder="如 人工工时" />
            </Form.Item>
            <Form.Item name="unit" label="计量单位">
              <Select options={UNIT_OPTIONS} />
            </Form.Item>
            <Form.Item name="default_rate" label="默认费率">
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="is_billable" label="可向客户计费" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ExpenseTypeManagement;
