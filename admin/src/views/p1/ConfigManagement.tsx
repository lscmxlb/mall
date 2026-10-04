import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Popconfirm, Tag, Select } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { configApi } from '../../services/api';

const { Option } = Select;

const ConfigManagement: React.FC = () => {
  const [configs, setConfigs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingConfig, setEditingConfig] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await configApi.list();
      setConfigs(res.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingConfig) {
        await configApi.update(editingConfig.id, values);
        message.success('配置已更新');
      } else {
        await configApi.create(values);
        message.success('配置已创建');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await configApi.delete(id);
      message.success('配置已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const groupMap: Record<string, string> = {
    site: '站点配置', payment: '支付配置', notification: '通知配置',
    integral: '积分配置', shipping: '配送配置', other: '其他',
  };

  const columns = [
    { title: '配置键', dataIndex: 'key', key: 'key' },
    { title: '分组', dataIndex: 'group', key: 'group', render: (v: string) => groupMap[v] || v },
    { title: '配置值', dataIndex: 'value', key: 'value', ellipsis: true },
    { title: '类型', dataIndex: 'value_type', key: 'value_type' },
    { title: '公开', dataIndex: 'is_public', key: 'is_public', render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '公开' : '私有'}</Tag> },
    { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true, render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <>
          <Button type="link" icon={<EditOutlined />} onClick={() => { setEditingConfig(record); form.setFieldsValue(record); setModalVisible(true); }} />
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>全局配置</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingConfig(null); form.resetFields(); setModalVisible(true); }}>
          新增配置
        </Button>
      </div>
      <Table columns={columns} dataSource={configs} rowKey="id" loading={loading} />
      <Modal title={editingConfig ? '编辑配置' : '新增配置'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="key" label="配置键" rules={[{ required: true }]}>
            <Input disabled={!!editingConfig} />
          </Form.Item>
          <Form.Item name="group" label="分组" initialValue="other">
            <Select>
              <Option value="site">站点配置</Option>
              <Option value="payment">支付配置</Option>
              <Option value="notification">通知配置</Option>
              <Option value="integral">积分配置</Option>
              <Option value="shipping">配送配置</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="value" label="配置值" rules={[{ required: true }]}>
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="value_type" label="值类型" initialValue="string">
            <Select>
              <Option value="string">字符串</Option>
              <Option value="number">数字</Option>
              <Option value="json">JSON</Option>
              <Option value="bool">布尔值</Option>
            </Select>
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="is_public" label="是否公开" valuePropName="checked" initialValue={false}>
            <Input type="checkbox" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ConfigManagement;
