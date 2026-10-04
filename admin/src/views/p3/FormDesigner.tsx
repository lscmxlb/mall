import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, Tag, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, EyeOutlined } from '@ant-design/icons';
import { formApi } from '../../services/api';

const { TextArea } = Input;

const FormDesigner: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [submissionsVisible, setSubmissionsVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [submissions, setSubmissions] = useState<any[]>([]);
  const [currentForm, setCurrentForm] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await formApi.listFormsAdmin();
      setData(res.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSave = async (values: any) => {
    try {
      if (editing) {
        await formApi.updateForm(editing.id, values);
        message.success('更新成功');
      } else {
        await formApi.createForm(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    try {
      await formApi.deleteForm(id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const handleViewSubmissions = async (record: any) => {
    setCurrentForm(record);
    try {
      const res = await formApi.getFormSubmissions(record.id);
      setSubmissions(res.results || []);
      setSubmissionsVisible(true);
    } catch { message.error('获取提交数据失败'); }
  };

  const statusMap: Record<string, { color: string; text: string }> = {
    draft: { color: 'default', text: '草稿' },
    active: { color: 'success', text: '启用' },
    inactive: { color: 'error', text: '停用' },
  };

  const columns = [
    { title: '表单名称', dataIndex: 'name', key: 'name' },
    { title: '标识', dataIndex: 'form_code', key: 'form_code' },
    { title: '类型', dataIndex: 'form_type_display', key: 'form_type_display' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (s: string) => <Tag color={statusMap[s]?.color}>{statusMap[s]?.text}</Tag>,
    },
    { title: '提交次数', dataIndex: 'submit_count', key: 'submit_count', width: 100 },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
    {
      title: '操作', key: 'action',
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue(r); setModalVisible(true); }}>编辑</Button>
          <Button size="small" icon={<EyeOutlined />} onClick={() => handleViewSubmissions(r)}>提交数据</Button>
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
        <h2>可视化表单设计器</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          新建表单
        </Button>
      </div>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
      <Modal title={editing ? '编辑表单' : '新建表单'} open={modalVisible} onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()} width={700}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="表单名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="form_code" label="表单标识" rules={[{ required: true }]}>
            <Input placeholder="如: feedback_2026" />
          </Form.Item>
          <Form.Item name="form_type" label="表单类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '意见反馈', value: 'feedback' },
              { label: '问卷调查', value: 'survey' },
              { label: '报名表单', value: 'registration' },
              { label: '自定义', value: 'custom' },
            ]} />
          </Form.Item>
          <Form.Item name="description" label="表单描述">
            <TextArea rows={2} />
          </Form.Item>
          <Form.Item name="fields" label="字段配置(JSON)" tooltip="表单字段的JSON配置">
            <TextArea rows={6} placeholder='[{"name":"title","type":"text","required":true}]' />
          </Form.Item>
        </Form>
      </Modal>
      <Modal title={`提交数据 - ${currentForm?.name}`} open={submissionsVisible} onCancel={() => setSubmissionsVisible(false)}
        footer={null} width={800}>
        <Table dataSource={submissions} rowKey="id" size="small" pagination={{ pageSize: 10 }}>
          <Table.Column title="ID" dataIndex="id" width={60} />
          <Table.Column title="用户" dataIndex="username" width={100} render={(v: any) => v || '匿名'} />
          <Table.Column title="提交数据" dataIndex="data" render={(d: any) => JSON.stringify(d)} />
          <Table.Column title="提交时间" dataIndex="created_at" width={180} />
        </Table>
      </Modal>
    </div>
  );
};

export default FormDesigner;
