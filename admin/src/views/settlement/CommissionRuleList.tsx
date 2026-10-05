import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, Switch, Modal, Form, Input, InputNumber, Select } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { settlementApi } from '../../services/settlementApi';
import { categoryApi } from '../../services/api';

const CommissionRuleList: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await settlementApi.commissionRules();
      const list = res?.data?.results || res?.data || res?.results || res || [];
      setData(Array.isArray(list) ? list : []);
    } catch {
      message.error('获取抽佣规则失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchCategories = async () => {
    try {
      const res = await categoryApi.listFlat();
      const list = res?.data?.results || res?.data || res?.results || [];
      setCategories(Array.isArray(list) ? list : []);
    } catch {
      // 类目下拉失败不阻塞规则列表
    }
  };

  useEffect(() => { fetchData(); fetchCategories(); }, []);

  const handleDelete = async (id: number) => {
    try {
      await settlementApi.deleteCommissionRule(id);
      message.success('已删除');
      fetchData();
    } catch (e: any) { message.error(e?.message || '删除失败'); }
  };

  const handleSave = async (values: any) => {
    try {
      const payload = { ...values, rate: values.rate / 100 };
      if (editing) {
        await settlementApi.updateCommissionRule(editing.id, payload);
        message.success('更新成功');
      } else {
        await settlementApi.createCommissionRule(payload);
        message.success('创建成功');
      }
      setModalOpen(false);
      setEditing(null);
      form.resetFields();
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.setFieldsValue({ ...record, category: record.category ?? undefined, rate: Number(record.rate) * 100 });
    setModalOpen(true);
  };

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    setModalOpen(true);
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '类目', dataIndex: 'category_name', key: 'category_name', render: (v: string) => v || <Tag>默认规则</Tag> },
    { title: '抽佣比例', dataIndex: 'rate', key: 'rate', render: (v: string) => `${(Number(v) * 100).toFixed(1)}%` },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag> },
    {
      title: '操作',
      key: 'action',
      render: (_: any, r: any) => (
        <Space>
          <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(r)}>编辑</Button>
          <Popconfirm title="确定删除？" onConfirm={() => handleDelete(r.id)}>
            <Button type="link" size="small" icon={<DeleteOutlined />} danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <span>抽佣规则管理（类目留空 = 全局默认费率；商家档案的费率优先于类目规则）</span>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增规则</Button>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id" pagination={false} />
      <Modal title={editing ? '编辑抽佣规则' : '新增抽佣规则'} open={modalOpen} onCancel={() => setModalOpen(false)} footer={null}>
        <Form form={form} layout="vertical" onFinish={handleSave} initialValues={{ rate: 5, is_active: true }}>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}><Input /></Form.Item>
          <Form.Item name="category" label="商品类目" extra="留空 = 全局默认规则">
            <Select allowClear placeholder="默认规则" showSearch optionFilterProp="label">
              {categories.map((c) => <Select.Option key={c.id} value={c.id} label={c.name}>{c.name}</Select.Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="rate" label="抽佣比例(%)" rules={[{ required: true }]}><InputNumber min={0} max={100} step={0.5} style={{ width: '100%' }} addonAfter="%" /></Form.Item>
          <Form.Item name="is_active" label="是否启用" valuePropName="checked"><Switch /></Form.Item>
          <Form.Item><Button type="primary" htmlType="submit" block>保存</Button></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CommissionRuleList;
