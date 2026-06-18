import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, Tag, Space, message, Popconfirm, Card, Row, Col } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, PoweroffOutlined, ThunderboltOutlined } from '@ant-design/icons';
import { pluginApi } from '../../services/api';

const { TextArea } = Input;

const PluginMarket: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await pluginApi.listPluginsAdmin();
      setData(res.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSave = async (values: any) => {
    try {
      if (editing) {
        await pluginApi.updatePlugin(editing.id, values);
        message.success('更新成功');
      } else {
        await pluginApi.createPlugin(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    try {
      await pluginApi.deletePlugin(id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const handleInstall = async (id: number) => {
    try {
      await pluginApi.installPlugin(id);
      message.success('安装成功');
      fetchData();
    } catch { message.error('安装失败'); }
  };

  const handleEnable = async (id: number) => {
    try {
      await pluginApi.enablePlugin(id);
      message.success('启用成功');
      fetchData();
    } catch { message.error('启用失败'); }
  };

  const handleDisable = async (id: number) => {
    try {
      await pluginApi.disablePlugin(id);
      message.success('禁用成功');
      fetchData();
    } catch { message.error('禁用失败'); }
  };

  const statusMap: Record<string, { color: string; text: string }> = {
    inactive: { color: 'default', text: '未安装' },
    installed: { color: 'processing', text: '已安装' },
    enabled: { color: 'success', text: '已启用' },
    disabled: { color: 'warning', text: '已禁用' },
  };

  const columns = [
    { title: '插件名称', dataIndex: 'name', key: 'name' },
    { title: '标识', dataIndex: 'plugin_code', key: 'plugin_code' },
    { title: '版本', dataIndex: 'version', key: 'version', width: 80 },
    { title: '类型', dataIndex: 'plugin_type_display', key: 'plugin_type_display' },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (s: string) => <Tag color={statusMap[s]?.color}>{statusMap[s]?.text}</Tag>,
    },
    { title: '作者', dataIndex: 'author', key: 'author', width: 100 },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at', width: 180 },
    {
      title: '操作', key: 'action',
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditing(r); form.setFieldsValue(r); setModalVisible(true); }}>编辑</Button>
          {r.status === 'inactive' && (
            <Button size="small" type="primary" icon={<ThunderboltOutlined />} onClick={() => handleInstall(r.id)}>安装</Button>
          )}
          {r.status === 'installed' && (
            <Button size="small" style={{ background: '#52c41a' }} icon={<PoweroffOutlined />} onClick={() => handleEnable(r.id)}>启用</Button>
          )}
          {r.status === 'enabled' && (
            <Button size="small" danger icon={<PoweroffOutlined />} onClick={() => handleDisable(r.id)}>禁用</Button>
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
        <h2>插件市场</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          注册插件
        </Button>
      </div>
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        {['inactive', 'installed', 'enabled', 'disabled'].map(s => {
          const count = data.filter((d: any) => d.status === s).length;
          return (
            <Col span={6} key={s}>
              <Card size="small">
                <Tag color={statusMap[s]?.color}>{statusMap[s]?.text}</Tag>
                <span style={{ fontSize: 24, fontWeight: 'bold', marginLeft: 8 }}>{count}</span>
              </Card>
            </Col>
          );
        })}
      </Row>
      <Table columns={columns} dataSource={data} rowKey="id" loading={loading} />
      <Modal title={editing ? '编辑插件' : '注册插件'} open={modalVisible} onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()} width={700}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name="name" label="插件名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="plugin_code" label="插件标识" rules={[{ required: true }]}>
            <Input placeholder="如: alipay_oss" />
          </Form.Item>
          <Form.Item name="version" label="版本号" initialValue="1.0.0">
            <Input />
          </Form.Item>
          <Form.Item name="plugin_type" label="插件类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '支付插件', value: 'payment' },
              { label: '物流插件', value: 'shipping' },
              { label: '通知插件', value: 'notification' },
              { label: '存储插件', value: 'storage' },
              { label: '营销插件', value: 'marketing' },
              { label: '工具插件', value: 'tool' },
              { label: '其他', value: 'other' },
            ]} />
          </Form.Item>
          <Form.Item name="description" label="插件描述">
            <TextArea rows={2} />
          </Form.Item>
          <Form.Item name="author" label="作者">
            <Input />
          </Form.Item>
          <Form.Item name="config" label="插件配置(JSON)">
            <TextArea rows={4} placeholder='{"key": "value"}' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default PluginMarket;
