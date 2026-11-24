import React, { useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Select, Space, Switch,
  Table, Tabs, Tag, message,
} from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, UserSelect, useOptions } from './shared';

const { Option } = Select;

const splitCodes = (value?: string): string[] =>
  (value || '')
    .split(/[,，\s]+/)
    .map((item) => item.trim())
    .filter(Boolean);

const WaterVerify: React.FC = () => {
  const [keyword, setKeyword] = useState('');
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any>(null);
  const [redeeming, setRedeeming] = useState<any>(null);
  const [form] = Form.useForm();
  const stores = useOptions('/store/admin/list/');

  const search = async (value?: string) => {
    const key = (value ?? keyword).trim();
    if (!key) {
      message.warning('请输入核销码、手机号、水票号或配送单号');
      return;
    }
    setLoading(true);
    try {
      const res = await apiClient.get('/water/redemption/lookup/', { keyword: key });
      setData(res.data);
      setSearched(true);
    } catch (error: any) {
      message.error(error?.message || '查询失败');
    } finally {
      setLoading(false);
    }
  };

  const openRedeem = (payload: {
    accounts: any[];
    accountId?: number;
    deliveryOrder?: any;
  }) => {
    if (!payload.accounts.length) {
      message.warning('该客户没有可用的水票账户');
      return;
    }
    const bucketCount = payload.deliveryOrder?.total_buckets || 1;
    setRedeeming(payload);
    form.resetFields();
    form.setFieldsValue({
      ticket_account: payload.accountId || payload.accounts[0].id,
      verify_buckets: bucketCount,
      delivery_order: payload.deliveryOrder?.id,
      verify_type: payload.deliveryOrder
        ? (payload.deliveryOrder.delivery_type === 1 ? 1 : 2)
        : undefined,
    });
  };

  const submitRedeem = async () => {
    const values = await form.validateFields();
    const payload: Record<string, any> = {
      ticket_account: values.ticket_account,
      verify_buckets: values.verify_buckets,
      verify_type: values.verify_type,
      verify_code: values.verify_code || '',
      deposit_count: values.deposit_count,
      consume_vehicle_stock: !!values.consume_vehicle_stock,
      bucket_nos: splitCodes(values.bucket_nos),
      store: values.store,
      remark: values.remark || '后台核销',
    };
    if (values.delivery_order) payload.delivery_order = values.delivery_order;
    try {
      const res = await apiClient.post('/water/redemption/redeem/', payload);
      message.success(res.data?.created === false ? '该配送单已核销过，未重复扣减' : '核销成功');
      setRedeeming(null);
      form.resetFields();
      if (searched) search(data?.keyword || keyword);
    } catch (error: any) {
      message.error(error?.message || '核销失败');
    }
  };

  const accountsOfUser = (userId: number) => {
    const user = (data?.users || []).find((row: any) => row.id === userId);
    return user?.accounts || [];
  };

  const userColumns = [
    { title: '用户名', dataIndex: 'username', width: 120 },
    { title: '姓名', dataIndex: 'name', width: 110 },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    {
      title: '水票剩余', dataIndex: 'remaining_buckets', width: 100,
      render: (v: number) => <Tag color={v > 0 ? 'green' : 'default'}>{v} 桶</Tag>,
    },
    {
      title: '押桶剩余', key: 'deposit', width: 100,
      render: (_: any, row: any) => `${row.deposit?.remaining_buckets ?? 0} 桶`,
    },
    {
      title: '押金余额', key: 'deposit_amount', width: 110,
      render: (_: any, row: any) => amountText(row.deposit?.paid_amount),
    },
    { title: '欠桶', dataIndex: 'pending_debt_buckets', width: 90 },
    {
      title: '可用额度', dataIndex: 'credit_available', width: 100,
    },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button type="link" size="small" onClick={() => openRedeem({ accounts: row.accounts })}>
          核销
        </Button>
      ),
    },
  ];

  const accountColumns = [
    { title: '水票号', dataIndex: 'ticket_no', width: 170 },
    { title: '商品', dataIndex: 'product_name', width: 160 },
    { title: '总桶数', dataIndex: 'total_buckets', width: 90 },
    { title: '已用', dataIndex: 'used_buckets', width: 80 },
    {
      title: '剩余', dataIndex: 'remaining_buckets', width: 90,
      render: (v: number) => <Tag color={v > 0 ? 'green' : 'default'}>{v}</Tag>,
    },
    {
      title: '有效期', key: 'valid', width: 190,
      render: (_: any, row: any) => `${row.valid_start || '-'} ~ ${row.valid_end || '-'}`,
    },
    { title: '状态', dataIndex: 'status_display', width: 90 },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => openRedeem({ accounts: [row], accountId: row.id })}
        >
          核销
        </Button>
      ),
    },
  ];

  const orderColumns = [
    { title: '配送单号', dataIndex: 'order_sn', width: 160 },
    { title: '客户', dataIndex: 'user_name', width: 100 },
    { title: '商品', dataIndex: 'product_name', width: 150 },
    { title: '桶数', dataIndex: 'total_buckets', width: 80 },
    { title: '配送方式', dataIndex: 'delivery_type_display', width: 100 },
    { title: '自提码', dataIndex: 'pickup_code', width: 100 },
    { title: '金额', dataIndex: 'total_amount', width: 100, render: amountText },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: number, row: any) => (
        <Tag color={v === 4 ? 'green' : v === 5 ? 'default' : 'blue'}>
          {row.status_display || v}
        </Tag>
      ),
    },
    { title: '创建时间', dataIndex: 'created_at', width: 170 },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          disabled={row.status === 5}
          onClick={() => openRedeem({
            accounts: accountsOfUser(row.user_id),
            deliveryOrder: row,
          })}
        >
          核销
        </Button>
      ),
    },
  ];

  const verifyColumns = [
    { title: '核销时间', dataIndex: 'verify_time', width: 180 },
    { title: '客户', dataIndex: 'user_name', width: 110 },
    { title: '水票商品', dataIndex: 'product_name', width: 150 },
    { title: '核销方式', dataIndex: 'verify_type_display', width: 100 },
    { title: '桶数', dataIndex: 'verify_buckets', width: 80 },
    { title: '核销码', dataIndex: 'verify_code', width: 110 },
    { title: '配送单号', dataIndex: 'order_sn', width: 160 },
    { title: '门店', dataIndex: 'store_name', width: 130 },
    { title: '操作人', dataIndex: 'verify_by_name', width: 110 },
  ];

  return (
    <Card title="水票核销台" bodyStyle={{ paddingTop: 16 }}>
      <Space.Compact style={{ width: '100%', maxWidth: 720, marginBottom: 16 }}>
        <Input
          allowClear
          placeholder="输入核销码 / 手机号 / 水票号 / 配送单号"
          value={keyword}
          onChange={(event) => setKeyword(event.target.value)}
          onPressEnter={() => search()}
        />
        <Button type="primary" icon={<SearchOutlined />} loading={loading} onClick={() => search()}>
          查询
        </Button>
      </Space.Compact>
      <div style={{ color: '#8c8c8c', marginBottom: 16 }}>
        核销码为配送单自提码；输入手机号可带出客户全部水票与配送单。
      </div>

      <Tabs
        items={[
          {
            key: 'users',
            label: `客户（${data?.users?.length || 0}）`,
            children: (
              <Table
                size="middle"
                rowKey="id"
                loading={loading}
                columns={userColumns}
                dataSource={data?.users || []}
                scroll={{ x: 1100 }}
                pagination={false}
              />
            ),
          },
          {
            key: 'accounts',
            label: `水票账户（${data?.accounts?.length || 0}）`,
            children: (
              <Table
                size="middle"
                rowKey="id"
                loading={loading}
                columns={accountColumns}
                dataSource={data?.accounts || []}
                scroll={{ x: 1000 }}
                pagination={false}
              />
            ),
          },
          {
            key: 'orders',
            label: `配送单（${data?.orders?.length || 0}）`,
            children: (
              <Table
                size="middle"
                rowKey="id"
                loading={loading}
                columns={orderColumns}
                dataSource={data?.orders || []}
                scroll={{ x: 1200 }}
                pagination={false}
              />
            ),
          },
          {
            key: 'verifies',
            label: `核销记录（${data?.verifies?.length || 0}）`,
            children: (
              <Table
                size="middle"
                rowKey="id"
                loading={loading}
                columns={verifyColumns}
                dataSource={data?.verifies || []}
                scroll={{ x: 1150 }}
                pagination={false}
              />
            ),
          },
        ]}
      />

      <Modal
        title="水票核销"
        open={!!redeeming}
        width={620}
        onOk={submitRedeem}
        onCancel={() => setRedeeming(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="ticket_account" label="水票账户" rules={[{ required: true }]}>
            <Select
              options={(redeeming?.accounts || []).map((row: any) => ({
                value: row.id,
                label: `${row.ticket_no}｜${row.product_name}｜剩余 ${row.remaining_buckets}`,
              }))}
            />
          </Form.Item>
          <Form.Item name="verify_buckets" label="核销桶数" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item
            name="delivery_order"
            label="关联配送单 ID（自提/配送履约核销时填写）"
            extra="填写后会校验客户一致，并同步配送单状态、车辆收入与欠桶"
          >
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="verify_type" label="核销方式">
            <Select allowClear>
              <Option value={1}>网点自提</Option>
              <Option value={2}>上门配送</Option>
            </Select>
          </Form.Item>
          <Form.Item name="verify_code" label="核销码（配送单有自提码时必须填写）">
            <Input allowClear />
          </Form.Item>
          <Form.Item name="deposit_count" label="实际收押桶数（少于配送桶数会自动登记欠桶）">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="bucket_nos" label="桶编号（可选，多个用逗号分隔）">
            <Input allowClear placeholder="BK2024..., BK2025..." />
          </Form.Item>
          <Form.Item name="store" label="核销门店">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={stores.map((row: any) => ({ value: row.id, label: row.name }))}
            />
          </Form.Item>
          <Form.Item name="consume_vehicle_stock" label="同步扣减车辆库存" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="remark" label="备注" initialValue="后台核销">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <div style={{ marginTop: 16 }}>
        <UserSelect
          placeholder="按客户快速核销"
          onChange={(value) => {
            if (!value) return;
            const user = (data?.users || []).find((row: any) => row.id === value);
            if (user) openRedeem({ accounts: user.accounts });
            else message.info('请先按手机号或水票号查询该客户');
          }}
        />
      </div>
    </Card>
  );
};

export default WaterVerify;