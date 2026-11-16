import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Popconfirm, Tag, Select, Switch, Tree } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { displayApi } from '../../services/api';

const { Option } = Select;

const NavigationManagement: React.FC = () => {
  const [navigations, setNavigations] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingItem, setEditingItem] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await displayApi.listNavigationAdmin();
      setNavigations(res.data?.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingItem) {
        await displayApi.updateNavigation(editingItem.id, values);
        message.success('导航已更新');
      } else {
        await displayApi.createNavigation(values);
        message.success('导航已创建');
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
      await displayApi.deleteNavigation(id);
      message.success('已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const columns = [
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '位置', dataIndex: 'position', key: 'position', render: (v: string) => {
      const map: Record<string, string> = { header: '顶部', footer: '底部', sidebar: '侧边', mobile: '移动端' };
      return map[v] || v;
    }},
    { title: '图标', dataIndex: 'icon', key: 'icon', render: (v: string) => v || '-' },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order' },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag> },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <>
          <Button type="link" icon={<EditOutlined />} onClick={() => { setEditingItem(record); form.setFieldsValue(record); setModalVisible(true); }} />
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
        <h2>导航菜单管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingItem(null); form.resetFields(); setModalVisible(true); }}>
          新增导航
        </Button>
      </div>
      <Table columns={columns} dataSource={navigations} rowKey="id" loading={loading} />
      <Modal title={editingItem ? '编辑导航' : '新增导航'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="position" label="位置" initialValue="header">
            <Select><Option value="header">顶部</Option><Option value="footer">底部</Option><Option value="sidebar">侧边</Option><Option value="mobile">移动端</Option></Select>
          </Form.Item>
          <Form.Item name="icon" label="图标类名"><Input placeholder="如: HomeOutlined" /></Form.Item>
          <Form.Item name="target_type" label="跳转类型" initialValue="page">
            <Select><Option value="page">内部页面</Option><Option value="product">商品</Option><Option value="category">分类</Option><Option value="url">外部链接</Option></Select>
          </Form.Item>
          <Form.Item name="target_path" label="内部路径"><Input /></Form.Item>
          <Form.Item name="target_url" label="外部链接"><Input /></Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0}><InputNumber /></Form.Item>
          <Form.Item name="is_active" label="是否启用" valuePropName="checked" initialValue={true}><Switch /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default NavigationManagement;
