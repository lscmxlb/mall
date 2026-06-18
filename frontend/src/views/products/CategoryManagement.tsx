import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, message, Popconfirm, Tag } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { api } from '../../services/api';

const { Option } = Select;

const CategoryManagement: React.FC = () => {
  const [categories, setCategories] = useState<any[]>([]);
  const [flatCategories, setFlatCategories] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingCategory, setEditingCategory] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const [treeRes, flatRes] = await Promise.all([
        api.get('/content/categories/'),
        api.get('/content/categories/flat/'),
      ]);
      const treeData = treeRes?.results ?? treeRes?.data?.results ?? [];
      const flatData = flatRes?.results ?? flatRes?.data?.results ?? [];
      setCategories(treeData);
      setFlatCategories(flatData);
    } catch (e) {
      console.error('Category fetch error:', e);
      message.error('加载分类失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingCategory) {
        await api.put(`/content/categories/${editingCategory.id}/update/`, values);
        message.success('分类已更新');
      } else {
        await api.post('/content/categories/create/', values);
        message.success('分类已创建');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch (e: any) {
      message.error(e.response?.data?.error || '操作失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.delete(`/content/categories/${id}/delete/`);
      message.success('分类已删除');
      fetchData();
    } catch (e: any) {
      message.error(e.response?.data?.error || '删除失败');
    }
  };

  const handleEdit = (record: any) => {
    setEditingCategory(record);
    form.setFieldsValue(record);
    setModalVisible(true);
  };

  const handleAdd = (parent?: any) => {
    setEditingCategory(null);
    form.resetFields();
    if (parent) form.setFieldValue('parent_id', parent.id);
    setModalVisible(true);
  };

  // Flatten tree for table display
  const flattenTree = (items: any[], depth = 0): any[] => {
    let result: any[] = [];
    for (const item of items) {
      result.push({ ...item, _depth: depth });
      if (item.children?.length) {
        result = result.concat(flattenTree(item.children, depth + 1));
      }
    }
    return result;
  };

  const flatData = flattenTree(categories);

  const columns = [
    {
      title: '分类名称',
      dataIndex: 'name',
      key: 'name',
      render: (v: string, r: any) => (
        <span>
          {'— '.repeat(r._depth)}{v}
          {r._depth > 0 && <Tag color="blue" style={{ marginLeft: 4 }}>子分类</Tag>}
        </span>
      ),
    },
    { title: 'Slug', dataIndex: 'slug', key: 'slug', width: 150 },
    { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true },
    {
      title: '操作',
      key: 'actions',
      width: 200,
      render: (_: any, record: any) => (
        <span>
          <Button type="link" size="small" onClick={() => handleAdd(record)}>添加子分类</Button>
          <Button type="link" size="small" onClick={() => handleEdit(record)}>编辑</Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" danger size="small">删除</Button>
          </Popconfirm>
        </span>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>商品分类管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingCategory(null); form.resetFields(); setModalVisible(true); }}>
          新建分类
        </Button>
      </div>

      <Table
        columns={columns}
        dataSource={flatData}
        rowKey="id"
        loading={loading}
        pagination={false}
        size="middle"
      />

      <Modal
        title={editingCategory ? '编辑分类' : '新建分类'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => { setModalVisible(false); form.resetFields(); }}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="分类名称" rules={[{ required: true, message: '请输入分类名称' }]}>
            <Input placeholder="如：电子产品" />
          </Form.Item>
          <Form.Item name="slug" label="URL标识">
            <Input placeholder="留空自动生成" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="分类描述" />
          </Form.Item>
          <Form.Item name="parent_id" label="父分类">
            <Select allowClear placeholder="无（顶级分类）">
              {flatCategories.map(c => (
                <Option key={c.id} value={c.id}>{c.name}</Option>
              ))}
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CategoryManagement;
