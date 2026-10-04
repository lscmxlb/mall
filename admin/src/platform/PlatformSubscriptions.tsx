import React, { useCallback, useEffect, useState } from 'react';
import {
  Button,
  Card,
  DatePicker,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import type { Dayjs } from 'dayjs';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import {
  consoleApi,
  hasConsolePermission,
  type SubscriptionInfo,
  type TenantBrief,
} from '../services/consoleApi';

interface CreateFormValues {
  tenant_code: string;
  domain: string;
  range?: [Dayjs, Dayjs];
  amount?: number;
}

const SUB_STATUS_COLORS: Record<string, string> = {
  active: 'green',
  expired: 'red',
  cancelled: 'default',
};

const PlatformSubscriptions: React.FC = () => {
  const [list, setList] = useState<SubscriptionInfo[]>([]);
  const [loading, setLoading] = useState(false);
  const [tenants, setTenants] = useState<TenantBrief[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createForm] = Form.useForm<CreateFormValues>();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await consoleApi.subscriptions();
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
      await consoleApi.createSubscription({
        tenant_code: values.tenant_code,
        domain: values.domain,
        start_date: values.range?.[0]?.format('YYYY-MM-DD'),
        end_date: values.range?.[1]?.format('YYYY-MM-DD'),
        amount: values.amount ?? 0,
      });
      message.success('订阅创建成功');
      setCreateOpen(false);
      createForm.resetFields();
      load();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setCreating(false);
    }
  };

  const columns: ColumnsType<SubscriptionInfo> = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '租户', dataIndex: 'tenant_name', width: 150 },
    { title: '租户编码', dataIndex: 'tenant_code', width: 110 },
    { title: '计费域名', dataIndex: 'domain' },
    { title: '开始日期', dataIndex: 'start_date', width: 115 },
    { title: '结束日期', dataIndex: 'end_date', width: 115 },
    { title: '金额', dataIndex: 'amount', width: 110, render: (value: string) => `￥${value}` },
    {
      title: '状态',
      dataIndex: 'status_label',
      width: 90,
      render: (label: string, record) => <Tag color={SUB_STATUS_COLORS[record.status]}>{label}</Tag>,
    },
  ];

  return (
    <Card
      title="订阅管理"
      extra={
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>
            刷新
          </Button>
          {hasConsolePermission('platform:subscription:create') && (
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
              新建订阅
            </Button>
          )}
        </Space>
      }
    >
      <Table rowKey="id" size="middle" loading={loading} columns={columns} dataSource={list} />

      <Modal
        title="新建订阅"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={handleCreate}
        okText="创建"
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
          <Form.Item name="domain" label="计费域名" rules={[{ required: true, message: '请输入计费域名' }]}>
            <Input placeholder="如 shop.example.com" />
          </Form.Item>
          <Form.Item name="range" label="订阅周期">
            <DatePicker.RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="amount" label="金额（元）">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} placeholder="如 999.00" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default PlatformSubscriptions;
