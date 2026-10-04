import React, { useState, useEffect } from 'react';
import { Button, Table, Space, Tag, message, Modal, Form, Input, Select, Tabs, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import {
  fetchSystemConfigs, createSystemConfig, updateSystemConfig, deleteSystemConfig,
  fetchConfigs, createConfig, updateConfig, deleteConfig,
} from '../../services/systemService';

const { TextArea } = Input;

const GROUP_OPTIONS: { label: string; value: string }[] = [
  { label: '站点配置', value: 'site' },
  { label: '支付配置', value: 'payment' },
  { label: '通知配置', value: 'notification' },
  { label: '短信配置', value: 'sms' },
  { label: '积分配置', value: 'integral' },
  { label: '配送配置', value: 'shipping' },
  { label: '其他', value: 'other' },
];

const SMS_KEYS = ['sms_access_key_id', 'sms_access_key_secret', 'sms_sign_name', 'sms_template_code'];

const ALIPAY_KEYS = [
  'alipay_app_id', 'alipay_public_key', 'alipay_private_key', 'alipay_sandbox',
];
const WECHAT_KEYS = [
  'wechat_app_id', 'wechat_mch_id', 'wechat_api_v3_key',
  'wechat_serial_no', 'wechat_private_key', 'wechat_notify_url',
];

const SystemConfig: React.FC = () => {
  const [systemConfigs, setSystemConfigs] = useState<any[]>([]);
  const [configs, setConfigs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('system'); // 'system' | 'sms' | 'site' | ...
  const [modalVisible, setModalVisible] = useState(false);
  const [editingConfig, setEditingConfig] = useState<any>(null);
  const [form] = Form.useForm();

  useEffect(() => {
    loadAll();
  }, []);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [sysData, cfgData] = await Promise.all([
        fetchSystemConfigs(),
        fetchConfigs(),
      ]);
      setSystemConfigs(sysData);
      setConfigs(cfgData);
    } catch (error) {
      console.error('Failed to load configs:', error);
      message.error('加载配置失败');
    } finally {
      setLoading(false);
    }
  };

  const handleOpenModal = (record?: any, group?: string) => {
    setEditingConfig(record || { is_new: true, group: group || 'other' });
    form.setFieldsValue(record || { group: group || 'other', value_type: 'string', is_public: false });
    setModalVisible(true);
  };

  const handleModalOk = async () => {
    try {
      const values = await form.validateFields();
      // Convert value based on value_type
      if (values.value_type === 'json') {
        values.value = JSON.parse(values.value);
      } else if (values.value_type === 'number') {
        values.value = Number(values.value);
      } else if (values.value_type === 'bool') {
        values.value = values.value === 'true' || values.value === true;
      }

      if (editingConfig?.is_new || !editingConfig?.id) {
        await createConfig(values);
        message.success('配置创建成功');
      } else {
        await updateConfig(editingConfig.id, values);
        message.success('配置更新成功');
      }
      setModalVisible(false);
      loadAll();
    } catch (error: any) {
      if (error?.errorFields) return;
      console.error('Failed to save config:', error);
      message.error('保存配置失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await deleteConfig(id);
      message.success('配置已删除');
      loadAll();
    } catch (error) {
      console.error('Failed to delete config:', error);
      message.error('删除配置失败');
    }
  };

  const handleSystemDelete = async (key: string) => {
    try {
      await deleteSystemConfig(key);
      message.success('系统配置已删除');
      loadAll();
    } catch (error) {
      console.error('Failed to delete system config:', error);
      message.error('删除系统配置失败');
    }
  };

  // Build tab items: system configs tab + each group tab
  const tabItems = [
    {
      key: 'system',
      label: '系统配置',
      children: renderSystemTable(),
    },
    ...GROUP_OPTIONS.map(g => ({
      key: g.value,
      label: g.label,
      children: renderGroupTable(g.value, g.label),
    })),
  ];

  function renderSystemTable() {
    const columns = [
      { title: '配置键', dataIndex: 'key', key: 'key', ellipsis: true },
      {
        title: '值', dataIndex: 'value', key: 'value',
        render: (text: any) => typeof text === 'object' ? JSON.stringify(text) : String(text),
      },
      { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true },
      {
        title: '创建时间', dataIndex: 'created_at', key: 'created_at',
        render: (t: string) => new Date(t).toLocaleString(),
      },
      {
        title: '更新时间', dataIndex: 'updated_at', key: 'updated_at',
        render: (t: string) => new Date(t).toLocaleString(),
      },
      {
        title: '操作', key: 'action',
        render: (_: any, record: any) => (
          <Space>
            <Button icon={<EditOutlined />} size="small" onClick={() => handleSystemEdit(record)}>编辑</Button>
            <Popconfirm title="确定删除？" onConfirm={() => handleSystemDelete(record.key)}>
              <Button icon={<DeleteOutlined />} size="small" danger>删除</Button>
            </Popconfirm>
          </Space>
        ),
      },
    ];
    return (
      <Table columns={columns} dataSource={systemConfigs} rowKey="key" loading={loading} pagination={{ pageSize: 20 }} />
    );
  }

  const [systemForm] = Form.useForm();
  const [systemEditing, setSystemEditing] = useState<any>(null);

  const handleSystemEdit = (record: any) => {
    setSystemEditing(record.key);
    systemForm.setFieldsValue({
      key: record.key,
      value: typeof record.value === 'object' ? JSON.stringify(record.value) : record.value,
      description: record.description,
    });
  };

  const handleSystemSave = async (values: any) => {
    if (systemEditing) {
      await updateSystemConfig(systemEditing, { value: values.value, description: values.description });
      message.success('更新成功');
      setSystemEditing(null);
      loadAll();
    }
  };

  function renderGroupTable(group: string, label: string) {
    const groupConfigs = configs.filter(c => c.group === group);

    // SMS special view: show key-value pairs in a form-like layout
    if (group === 'sms') {
      const smsData = SMS_KEYS.map(k => {
        const item = groupConfigs.find(c => c.key === k);
        return {
          key: k,
          id: item?.id,
          value: item?.value || '',
          description: item?.description || '',
        };
      });

      const columns = [
        { title: '配置项', dataIndex: 'key', key: 'key', render: (k: string) => k.replace('sms_', '') },
        {
          title: '值', dataIndex: 'value', key: 'value',
          render: (v: string, record: any) =>
            isSensitiveKey(record.key) ? (v ? '******' : <Tag color="red">未配置</Tag>) : v,
        },
        { title: '描述', dataIndex: 'description', key: 'description' },
        {
          title: '操作', key: 'action',
          render: (_: any, record: any) => (
            <Button
              icon={<EditOutlined />}
              size="small"
              onClick={() => {
                setEditingConfig({ id: record.id, key: record.key, is_edit: true, group: 'sms' });
                form.setFieldsValue({ key: record.key, value: record.value, description: record.description, group: 'sms', value_type: 'string' });
                setModalVisible(true);
              }}
            >
              {record.id ? '编辑' : '添加'}
            </Button>
          ),
        },
      ];

      return (
        <div>
          <div style={{ marginBottom: 16, padding: 12, background: '#fffbe6', borderRadius: 4, fontSize: 13 }}>
            阿里云短信配置：填写以下 4 项后，手机号验证码登录将自动通过阿里云发送短信。未配置时降级为控制台打印。
          </div>
          <Table columns={columns} dataSource={smsData} rowKey="key" loading={loading} pagination={false} />
        </div>
      );
    }

    // Payment special view: show alipay & wechat pay config
    if (group === 'payment') {
      const alipayData = ALIPAY_KEYS.map(k => {
        const item = groupConfigs.find(c => c.key === k);
        return { key: k, id: item?.id, value: item?.value || '', description: item?.description || '' };
      });
      const wechatData = WECHAT_KEYS.map(k => {
        const item = groupConfigs.find(c => c.key === k);
        return { key: k, id: item?.id, value: item?.value || '', description: item?.description || '' };
      });

      const renderPaymentTable = (title: string, keys: string[], data: any[]) => (
        <div style={{ marginBottom: 24 }}>
          <h3 style={{ marginBottom: 12 }}>{title}</h3>
          <Table
            columns={[
              { title: '配置项', dataIndex: 'key', key: 'key', render: (k: string) => k.replace(/^(alipay_|wechat_)/, '') },
              {
                title: '值', dataIndex: 'value', key: 'value',
                render: (v: string, record: any) =>
                  isSensitiveKey(record.key) ? (v ? '******' : <Tag color="red">未配置</Tag>) : v,
              },
              { title: '描述', dataIndex: 'description', key: 'description' },
              {
                title: '操作', key: 'action',
                render: (_: any, record: any) => (
                  <Button
                    icon={<EditOutlined />}
                    size="small"
                    onClick={() => {
                      setEditingConfig({ id: record.id, key: record.key, is_edit: true, group: 'payment' });
                      form.setFieldsValue({ key: record.key, value: record.value, description: record.description, group: 'payment', value_type: 'string' });
                      setModalVisible(true);
                    }}
                  >
                    {record.id ? '编辑' : '添加'}
                  </Button>
                ),
              },
            ]}
            dataSource={data}
            rowKey="key"
            loading={loading}
            pagination={false}
          />
        </div>
      );

      return (
        <div>
          <div style={{ marginBottom: 16, padding: 12, background: '#e6f7ff', borderRadius: 4, fontSize: 13 }}>
            支付配置：配置支付宝和微信支付参数。配置完成后，用户可使用相应支付方式完成订单支付。
          </div>
          {renderPaymentTable('支付宝配置', ALIPAY_KEYS, alipayData)}
          {renderPaymentTable('微信支付配置', WECHAT_KEYS, wechatData)}
        </div>
      );
    }

    const columns = [
      { title: '配置键', dataIndex: 'key', key: 'key', ellipsis: true },
      {
        title: '值', dataIndex: 'value', key: 'value',
        render: (v: any, r: any) => r.value_type === 'json' ? JSON.stringify(v) : String(v),
      },
      { title: '类型', dataIndex: 'value_type', key: 'value_type', render: (t: string) => <Tag>{t}</Tag> },
      { title: '描述', dataIndex: 'description', key: 'description', ellipsis: true },
      {
        title: '更新时间', dataIndex: 'updated_at', key: 'updated_at',
        render: (t: string) => new Date(t).toLocaleString(),
      },
      {
        title: '操作', key: 'action',
        render: (_: any, record: any) => (
          <Space>
            <Button icon={<EditOutlined />} size="small" onClick={() => handleOpenModal(record)}>编辑</Button>
            <Popconfirm title="确定删除？" onConfirm={() => handleDelete(record.id)}>
              <Button icon={<DeleteOutlined />} size="small" danger>删除</Button>
            </Popconfirm>
          </Space>
        ),
      },
    ];

    return (
      <div>
        <Button
          type="dashed"
          icon={<PlusOutlined />}
          style={{ marginBottom: 16 }}
          onClick={() => handleOpenModal(undefined, group)}
        >
          添加配置
        </Button>
        <Table columns={columns} dataSource={groupConfigs} rowKey="id" loading={loading} pagination={{ pageSize: 20 }} />
      </div>
    );
  }

  function isSensitiveKey(key: string) {
    return key.includes('secret') || key.includes('key') || key.includes('password');
  }

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>系统配置管理</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={loadAll}>刷新</Button>
        </Space>
      </div>

      <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />

      {/* Config modal */}
      <Modal
        title={editingConfig?.is_edit ? '编辑配置' : editingConfig?.is_new ? '添加配置' : '编辑配置'}
        open={modalVisible}
        onOk={handleModalOk}
        onCancel={() => setModalVisible(false)}
        okText="保存"
        cancelText="取消"
      >
        <Form form={form} layout="vertical">
          <Form.Item name="key" label="配置键" rules={[{ required: true, message: '请输入配置键' }]}>
            <Input disabled={editingConfig?.is_edit} placeholder="例如: sms_access_key_id" />
          </Form.Item>
          <Form.Item name="group" label="分组" rules={[{ required: true, message: '请选择分组' }]}>
            <Select options={GROUP_OPTIONS} />
          </Form.Item>
          <Form.Item name="value" label="值" rules={[{ required: true, message: '请输入值' }]}>
            <TextArea rows={3} placeholder="配置值" />
          </Form.Item>
          <Form.Item name="value_type" label="值类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '字符串', value: 'string' },
              { label: '数字', value: 'number' },
              { label: 'JSON', value: 'json' },
              { label: '布尔值', value: 'bool' },
            ]} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <TextArea rows={2} placeholder="配置说明" />
          </Form.Item>
          <Form.Item name="is_public" label="是否公开" valuePropName="checked">
            <Select options={[
              { label: '否', value: false },
              { label: '是', value: true },
            ]} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SystemConfig;
