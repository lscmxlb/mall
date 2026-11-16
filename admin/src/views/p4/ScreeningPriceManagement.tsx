import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, Switch, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { screeningApi } from '../../services/api';

const ScreeningPriceManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await screeningApi.listPricesAdmin();
      setData(res.data?.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSave = async (values: any) => {
    try {
      if (editing) {
        await screeningApi.updatePrice(editing.id, values);
        message.success('更新成功');
      } else {
        await screeningApi.createPrice(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    try {
      await screeningApi.deletePrice(id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const columns = [
    { title: '区间标签', dataIndex: 'label', key: 'label' },
    { title: '最低价', dataIndex: 'min_price', key: 'min_price', width: 100, render: (v: string) => `¥${v}` },
    { title: '最高价', dataIndex: 'max_price', key: 'max_price', width: 100, render: (v: any) => v ? `¥${v}` : '无上限' },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 80 },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80, render: (v: boolean) => v ? '启用' : '停用' },
    {
      title: '操作', key: 'action', width: 150,
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue(r); setModalVisible(true); }}>编辑</Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(r.id)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2>价格筛选区间</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          添加区间
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
      <Modal title={editing ? '编辑区间' : '添加区间'} open={modalVisible} onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="label" label="区间标签" rules={[{ required: true }]}>
            <Input placeholder="如: 0-50元, 50-100元" />
          </Form.Item>
          <Form.Item name="min_price" label="最低价格" rules={[{ required: true }]} initialValue={0}>
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="max_price" label="最高价格(留空表示无上限)">
            <InputNumber min={0} step={0.01} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0}>
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue={true}>
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ScreeningPriceManagement;
