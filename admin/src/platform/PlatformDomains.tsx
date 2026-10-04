import React, { useCallback, useEffect, useState } from 'react';
import {
  Button,
  Card,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import {
  consoleApi,
  hasConsolePermission,
  type DomainInfo,
  type TenantBrief,
} from '../services/consoleApi';

const PlatformDomains: React.FC = () => {
  const [list, setList] = useState<DomainInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [tenants, setTenants] = useState<TenantBrief[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await consoleApi.domains();
      setList(payload.results || []);
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    consoleApi
      .tenants()
      .then((payload) => setTenants(payload.results || []))
      .catch(() => {});
  }, [load]);

  const handleCreate = async () => {
    const values = await createForm.validateFields();
    setCreating(true);
    try {
      await consoleApi.createDomain(values);
      message.success('域名绑定成功');
      setCreateOpen(false);
      createForm.resetFields();
      load();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (record: DomainInfo) => {
    try {
      await consoleApi.deleteDomain(record.id);
      message.success(`已解绑 ${record.domain}`);
      load();
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const columns: ColumnsType<DomainInfo> = [
    { title: '域名', dataIndex: 'domain' },
    { title: '租户', dataIndex: 'tenant_name', width: 160 },
    { title: '租户编码', dataIndex: 'tenant_code', width: 110 },
    {
      title: '主域名',
      dataIndex: 'is_primary',
      width: 80,
      render: (value: boolean) => (value ? <Tag color="blue">主</Tag> : '-'),
    },
    {
      title: '校验状态',
      dataIndex: 'verified',
      width: 90,
      render: (value: boolean) => (value ? <Tag color="green">已验证</Tag> : <Tag>未验证</Tag>),
    },
    { title: '绑定时间', dataIndex: 'created_at', width: 165 },
    {
      title: '操作',
      key: 'actions',
      width: 100,
      render: (_, record) =>
        hasConsolePermission('platform:domain:delete') ? (
          <Popconfirm
            title={`解绑域名 ${record.domain}？`}
            description="解绑后该域名将无法访问对应租户站点。"
            onConfirm={() => handleDelete(record)}
          >
            <Button type="link" danger size="small">
              解绑
            </Button>
          </Popconfirm>
        ) : null,
    },
  ];

  return (
    <Card
      title="域名管理"
      extra={
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>
            刷新
          </Button>
          {hasConsolePermission('platform:domain:create') && (
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
              绑定域名
            </Button>
          )}
        </Space>
      }
    >
      <Table rowKey="id" size="middle" loading={loading} columns={columns} dataSource={list} />

      <Modal
        title="绑定域名"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={handleCreate}
        okText="绑定"
        confirmLoading={creating}
        destroyOnClose
      >
        <Form form={createForm} layout="vertical" preserve={false}>
          <Form.Item name="tenant_code" label="租户" rules={[{ required: true, message: '请选择租户' }]}>
            <Select
              placeholder="选择租户"
              options={tenants.map((tenant) => ({
                value: tenant.code,
                label: `${tenant.name}（${tenant.code}）`,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="domain"
            label="域名"
            rules={[{ required: true, message: '请输入域名' }]}
          >
            <Input placeholder="如 shop.example.com" />
          </Form.Item>
          <Form.Item name="is_primary" label="设为主域名" valuePropName="checked" initialValue={false}>
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default PlatformDomains;
