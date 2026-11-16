import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, InputNumber, message, Popconfirm, Tag, Select, Switch, DatePicker } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { displayApi } from '../../services/api';

const { Option } = Select;

const SlideManagement: React.FC = () => {
  const [slides, setSlides] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingItem, setEditingItem] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await displayApi.listSlidesAdmin();
      setSlides(res.data?.results || []);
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
        await displayApi.updateSlide(editingItem.id, values);
        message.success('轮播图已更新');
      } else {
        await displayApi.createSlide(values);
        message.success('轮播图已创建');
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
      await displayApi.deleteSlide(id);
      message.success('已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const columns = [
    { title: '标题', dataIndex: 'title', key: 'title' },
    { title: '位置', dataIndex: 'position', key: 'position', render: (v: string) => {
      const map: Record<string, string> = { home: '首页', category: '分类页', product: '商品详情页' };
      return map[v] || v;
    }},
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order' },
    { title: '状态', dataIndex: 'is_active', key: 'is_active', render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag> },
    { title: '点击', dataIndex: 'click_count', key: 'click_count' },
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
        <h2>轮播图管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingItem(null); form.resetFields(); setModalVisible(true); }}>
          新增轮播图
        </Button>
      </div>
      <Table columns={columns} dataSource={slides} rowKey="id" loading={loading} />
      <Modal title={editingItem ? '编辑轮播图' : '新增轮播图'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="title" label="标题" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="image_url" label="图片URL" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="position" label="位置" initialValue="home">
            <Select><Option value="home">首页</Option><Option value="category">分类页</Option><Option value="product">商品详情页</Option></Select>
          </Form.Item>
          <Form.Item name="target_type" label="跳转类型">
            <Select allowClear><Option value="product">商品</Option><Option value="category">分类</Option><Option value="article">文章</Option><Option value="url">外部链接</Option></Select>
          </Form.Item>
          <Form.Item name="target_url" label="跳转URL"><Input /></Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0}><InputNumber /></Form.Item>
          <Form.Item name="is_active" label="是否启用" valuePropName="checked" initialValue={true}><Switch /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SlideManagement;
