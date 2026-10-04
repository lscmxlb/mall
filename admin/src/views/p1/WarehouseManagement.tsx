import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Popconfirm, Tag, Select } from 'antd';
import { PlusOutlined, EditOutlined } from '@ant-design/icons';
import { warehouseApi } from '../../services/api';

const { Option } = Select;

const WarehouseManagement: React.FC = () => {
  const [warehouses, setWarehouses] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingWarehouse, setEditingWarehouse] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await warehouseApi.list();
      setWarehouses(res.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingWarehouse) {
        await warehouseApi.update(editingWarehouse.id, values);
        message.success('仓库已更新');
      } else {
        await warehouseApi.create(values);
        message.success('仓库已创建');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const columns = [
    { title: '仓库名称', dataIndex: 'name', key: 'name' },
    { title: '编码', dataIndex: 'code', key: 'code' },
    { title: '类型', dataIndex: 'type', key: 'type', render: (v: string) => {
      const map: Record<string, string> = { self: '自营', third_party: '第三方', store: '门店' };
      return map[v] || v;
    }},
    { title: '联系人', dataIndex: 'contact', key: 'contact' },
    { title: '电话', dataIndex: 'phone', key: 'phone' },
    { title: '地址', dataIndex: 'address', key: 'address', ellipsis: true },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag> },
    { title: '默认', dataIndex: 'is_default', key: 'is_default', render: (v: boolean) => v ? <Tag color="blue">默认</Tag> : '-' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Button type="link" icon={<EditOutlined />} onClick={() => { setEditingWarehouse(record); form.setFieldsValue(record); setModalVisible(true); }} />
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>仓库管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingWarehouse(null); form.resetFields(); setModalVisible(true); }}>
          新增仓库
        </Button>
      </div>
      <Table columns={columns} dataSource={warehouses} rowKey="id" loading={loading} />
      <Modal title={editingWarehouse ? '编辑仓库' : '新增仓库'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="仓库名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="仓库编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="type" label="仓库类型" initialValue="self">
            <Select>
              <Option value="self">自营仓库</Option>
              <Option value="third_party">第三方仓库</Option>
              <Option value="store">门店仓库</Option>
            </Select>
          </Form.Item>
          <Form.Item name="contact" label="联系人" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="联系电话" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="province" label="省份" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="city" label="城市" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="district" label="区县" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="address" label="详细地址" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="is_default" label="是否默认仓库" valuePropName="checked" initialValue={false}>
            <Input type="checkbox" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default WarehouseManagement;
