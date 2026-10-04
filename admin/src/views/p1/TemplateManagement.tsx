import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, message, Popconfirm, Tag } from 'antd';
import { PlusOutlined, DeleteOutlined } from '@ant-design/icons';
import { productsP1Api } from '../../services/api';

const TemplateManagement: React.FC = () => {
  const [specTemplates, setSpecTemplates] = useState<any[]>([]);
  const [paramsTemplates, setParamsTemplates] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [specModal, setSpecModal] = useState(false);
  const [paramsModal, setParamsModal] = useState(false);
  const [specForm] = Form.useForm();
  const [paramsForm] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const [specRes, paramsRes] = await Promise.all([
        productsP1Api.listSpecTemplates(),
        productsP1Api.listParamsTemplates(),
      ]);
      setSpecTemplates(specRes.results || []);
      setParamsTemplates(paramsRes.results || []);
    } catch (e) {
      message.error('加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleSpecSubmit = async () => {
    const values = await specForm.validateFields();
    try {
      await productsP1Api.createSpecTemplate(values);
      message.success('规格模板已创建');
      setSpecModal(false);
      specForm.resetFields();
      fetchData();
    } catch (e) {
      message.error('创建失败');
    }
  };

  const handleParamsSubmit = async () => {
    const values = await paramsForm.validateFields();
    try {
      let params = values.params;
      if (typeof params === 'string') {
        params = params.split('\n').map((line: string) => {
          const [name, required] = line.split(',');
          return { name: name.trim(), required: required?.trim() === 'true' };
        });
      }
      await productsP1Api.createParamsTemplate({ ...values, params });
      message.success('参数模板已创建');
      setParamsModal(false);
      paramsForm.resetFields();
      fetchData();
    } catch (e) {
      message.error('创建失败');
    }
  };

  const handleDeleteSpec = async (id: number) => {
    try {
      await productsP1Api.deleteSpecTemplate(id);
      message.success('已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const handleDeleteParams = async (id: number) => {
    try {
      await productsP1Api.deleteParamsTemplate(id);
      message.success('已删除');
      fetchData();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const specColumns = [
    { title: '模板名称', dataIndex: 'name', key: 'name' },
    { title: '规格类型', dataIndex: 'spec_type_name', key: 'spec_type_name' },
    { title: '规格值', dataIndex: 'spec_values', key: 'spec_values', render: (v: string[]) => Array.isArray(v) ? v.join(', ') : v },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Popconfirm title="确认删除?" onConfirm={() => handleDeleteSpec(record.id)}>
          <Button type="link" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];

  const paramsColumns = [
    { title: '模板名称', dataIndex: 'name', key: 'name' },
    { title: '参数', dataIndex: 'params', key: 'params', render: (v: any[]) => Array.isArray(v) ? v.map((p: any) => p.name).join(', ') : '-' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <Popconfirm title="确认删除?" onConfirm={() => handleDeleteParams(record.id)}>
          <Button type="link" danger icon={<DeleteOutlined />} />
        </Popconfirm>
      ),
    },
  ];

  return (
    <div>
      <h2>模板管理</h2>
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
          <h3>规格模板</h3>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setSpecModal(true)}>新增规格模板</Button>
        </div>
        <Table columns={specColumns} dataSource={specTemplates} rowKey="id" loading={loading} size="small" />
      </div>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
          <h3>参数模板</h3>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setParamsModal(true)}>新增参数模板</Button>
        </div>
        <Table columns={paramsColumns} dataSource={paramsTemplates} rowKey="id" loading={loading} size="small" />
      </div>
      <Modal title="新增规格模板" open={specModal} onOk={handleSpecSubmit} onCancel={() => setSpecModal(false)}>
        <Form form={specForm} layout="vertical">
          <Form.Item name="name" label="模板名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="spec_type_name" label="规格类型名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="spec_values" label="规格值（每行一个）" rules={[{ required: true }]}><Input.TextArea rows={4} /></Form.Item>
        </Form>
      </Modal>
      <Modal title="新增参数模板" open={paramsModal} onOk={handleParamsSubmit} onCancel={() => setParamsModal(false)}>
        <Form form={paramsForm} layout="vertical">
          <Form.Item name="name" label="模板名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="params" label="参数列表（每行格式：参数名,是否必填）" rules={[{ required: true }]}><Input.TextArea rows={5} placeholder="品牌,true&#10;型号,false&#10;颜色,true" /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default TemplateManagement;
