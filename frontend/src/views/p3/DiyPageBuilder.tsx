import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, DatePicker, InputNumber, Tag, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, SendOutlined } from '@ant-design/icons';
import { displayApi } from '../../services/api';
import dayjs from 'dayjs';

const { TextArea } = Input;

const DiyPageBuilder: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await displayApi.listDiyPagesAdmin();
      setData(res.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSave = async (values: any) => {
    try {
      if (editing) {
        await displayApi.updateDiyPage(editing.id, values);
        message.success('更新成功');
      } else {
        await displayApi.createDiyPage(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    try {
      await displayApi.deleteDiyPage(id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const handlePublish = async (id: number) => {
    try {
      await displayApi.publishDiyPage(id);
      message.success('发布成功');
      fetchData();
    } catch { message.error('发布失败'); }
  };

  const handleEdit = (record: any) => {
    setEditing(record);
    form.setFieldsValue({ ...record, publish_at: record.publish_at ? dayjs(record.publish_at) : null });
    setModalVisible(true);
  };

  const statusMap: Record<string, { color: string; text: string }> = {
    draft: { color: 'default', text: '草稿' },
    published: { color: 'success', text: '已发布' },
    offline: { color: 'error', text: '已下线' },
  };

  const columns = [
    { title: '页面名称', dataIndex: 'name', key: 'name' },
    { title: '页面标识', dataIndex: 'page_code', key: 'page_code' },
    { title: '类型', dataIndex: 'page_type_display', key: 'page_type_display' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (s: string) => <Tag color={statusMap[s]?.color}>{statusMap[s]?.text}</Tag>,
    },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 80 },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
    {
      title: '操作', key: 'action',
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => handleEdit(r)}>编辑</Button>
          {r.status !== 'published' && (
            <Button size="small" type="primary" icon={<SendOutlined />} onClick={() => handlePublish(r.id)}>发布</Button>
          )}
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
        <h2>DIY页面管理</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          新建页面
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
      <Modal title={editing ? '编辑页面' : '新建页面'} open={modalVisible} onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()} width={700}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="页面名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="page_code" label="页面标识" rules={[{ required: true }]}>
            <Input placeholder="如: home_v2" />
          </Form.Item>
          <Form.Item name="page_type" label="页面类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '首页', value: 'home' },
              { label: '活动页', value: 'activity' },
              { label: '自定义页', value: 'custom' },
            ]} />
          </Form.Item>
          <Form.Item name="components" label="组件配置(JSON)" tooltip="拖拽组件的JSON配置">
            <TextArea rows={6} placeholder='[{"type":"banner","props":{}}]' />
          </Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0}>
            <InputNumber min={0} />
          </Form.Item>
          <Form.Item name="publish_at" label="发布时间">
            <DatePicker showTime style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default DiyPageBuilder;
