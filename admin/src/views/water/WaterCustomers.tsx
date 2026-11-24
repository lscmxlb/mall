import React, { useState } from 'react';
import {
  Button, Card, Descriptions, Drawer, Input, Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, usePagedList } from './shared';

const WaterCustomers: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const list = usePagedList(
    (query) => apiClient.get('/water/customers/', query),
    filters,
    reloadToken,
  );

  const openDetail = async (row: any) => {
    setDetail({ customer: row });
    setDetailLoading(true);
    try {
      const res = await apiClient.get(`/water/customers/${row.id}/water/`);
      setDetail(res.data);
    } catch (error: any) {
      message.error(error?.message || '加载客户水账户失败');
      setDetail(null);
    } finally {
      setDetailLoading(false);
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '用户名', dataIndex: 'username', width: 130 },
    { title: '姓名', dataIndex: 'name', width: 110 },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    { title: '水票账户', dataIndex: 'accounts_count', width: 90 },
    {
      title: '水票剩余', dataIndex: 'remaining_buckets', width: 100,
      render: (v: number) => <Tag color={v > 0 ? 'green' : 'default'}>{v} 桶</Tag>,
    },
    { title: '预付配送桶', dataIndex: 'prepaid_delivery_buckets', width: 110 },
    { title: '押桶数', dataIndex: 'deposit_paid_buckets', width: 90 },
    { title: '押桶剩余', dataIndex: 'deposit_remaining_buckets', width: 100 },
    {
      title: '欠桶/欠款', key: 'debt', width: 150,
      render: (_: any, row: any) => (
        <span>
          <Tag color={row.pending_debt_buckets > 0 ? 'red' : 'default'}>
            {row.pending_debt_buckets} 桶
          </Tag>
          {amountText(row.pending_debt_amount)}
        </span>
      ),
    },
    { title: '可用额度', dataIndex: 'credit_available', width: 100 },
    { title: '配送次数', dataIndex: 'delivery_count', width: 90 },
    { title: '最近配送', dataIndex: 'last_delivery_at', width: 180, render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button type="link" size="small" onClick={() => openDetail(row)}>水账户</Button>
      ),
    },
  ];

  const customer = detail?.customer;
  const accounts = detail?.accounts || [];

  const TabsContent = () => (
    <Tabs
      items={[
        {
          key: 'accounts',
          label: '水票账户',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={accounts}
              pagination={false}
              columns={[
                { title: '水票号', dataIndex: 'ticket_no', width: 160 },
                { title: '商品', dataIndex: 'product_name', width: 150 },
                {
                  title: '总/已用/剩余', key: 'buckets', width: 130,
                  render: (_: any, row: any) =>
                    `${row.total_buckets} / ${row.used_buckets} / ${row.remaining_buckets}`,
                },
                {
                  title: '有效期', key: 'valid', width: 190,
                  render: (_: any, row: any) => `${row.valid_start || '-'} ~ ${row.valid_end || '-'}`,
                },
                { title: '状态', dataIndex: 'status_display', width: 90 },
              ]}
            />
          ),
        },
        {
          key: 'ticket-logs',
          label: '水票流水',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.ticket_logs || []}
              pagination={false}
              columns={[
                { title: '时间', dataIndex: 'created_at', width: 170 },
                { title: '类型', dataIndex: 'type_display', width: 100 },
                {
                  title: '变动', dataIndex: 'change_buckets', width: 80,
                  render: (v: number) => (
                    <span style={{ color: v >= 0 ? '#389e0d' : '#cf1322' }}>
                      {v > 0 ? `+${v}` : v}
                    </span>
                  ),
                },
                { title: '备注', dataIndex: 'remark', ellipsis: true },
              ]}
            />
          ),
        },
        {
          key: 'deposits',
          label: '押金单',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.deposits || []}
              pagination={false}
              columns={[
                { title: 'ID', dataIndex: 'id', width: 70 },
                { title: '桶数', dataIndex: 'deposit_count', width: 80 },
                { title: '押金', dataIndex: 'deposit_amount', width: 100, render: amountText },
                { title: '已付', dataIndex: 'paid_amount', width: 100, render: amountText },
                { title: '状态', dataIndex: 'status_display', width: 110 },
                { title: '创建时间', dataIndex: 'created_at', width: 170 },
              ]}
            />
          ),
        },
        {
          key: 'deposit-logs',
          label: '押金流水',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.deposit_logs || []}
              pagination={false}
              columns={[
                { title: '时间', dataIndex: 'created_at', width: 170 },
                { title: '类型', dataIndex: 'type_display', width: 100 },
                { title: '桶数', dataIndex: 'bucket_count', width: 80 },
                { title: '金额', dataIndex: 'amount', width: 100, render: amountText },
                { title: '备注', dataIndex: 'remark', ellipsis: true },
              ]}
            />
          ),
        },
        {
          key: 'debts',
          label: '欠桶记录',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.debts || []}
              pagination={false}
              columns={[
                { title: 'ID', dataIndex: 'id', width: 70 },
                { title: '欠桶', dataIndex: 'debt_buckets', width: 80 },
                { title: '欠款', dataIndex: 'debt_amount', width: 100, render: amountText },
                { title: '状态', dataIndex: 'status_display', width: 90 },
                { title: '门店', dataIndex: 'store_name', width: 130 },
                { title: '创建时间', dataIndex: 'created_at', width: 170 },
              ]}
            />
          ),
        },
        {
          key: 'verifies',
          label: '核销记录',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.verifies || []}
              pagination={false}
              columns={[
                { title: '时间', dataIndex: 'verify_time', width: 170 },
                { title: '方式', dataIndex: 'verify_type_display', width: 90 },
                { title: '桶数', dataIndex: 'verify_buckets', width: 80 },
                { title: '配送单', dataIndex: 'delivery_order', width: 90 },
                { title: '门店', dataIndex: 'store', width: 90 },
              ]}
            />
          ),
        },
        {
          key: 'orders',
          label: '配送单',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.delivery_orders || []}
              pagination={false}
              scroll={{ x: 900 }}
              columns={[
                { title: '配送单号', dataIndex: 'order_sn', width: 160 },
                { title: '桶数', dataIndex: 'total_buckets', width: 80 },
                { title: '配送方式', dataIndex: 'delivery_type_display', width: 90 },
                { title: '配送员', dataIndex: 'delivery_man_name', width: 110 },
                { title: '状态', dataIndex: 'status_display', width: 90 },
                { title: '金额', dataIndex: 'total_amount', width: 100, render: amountText },
                { title: '创建时间', dataIndex: 'created_at', width: 170 },
              ]}
            />
          ),
        },
        {
          key: 'buckets',
          label: '在借物理桶',
          children: (
            <Table
              size="small"
              rowKey="id"
              dataSource={detail?.buckets || []}
              pagination={false}
              columns={[
                { title: '桶号', dataIndex: 'bucket_no', width: 160 },
                { title: '状态', dataIndex: 'state_display', width: 130 },
                { title: '商品', dataIndex: 'product_name', width: 130 },
                { title: '门店', dataIndex: 'store_name', width: 130 },
                { title: '更新时间', dataIndex: 'updated_at', width: 170 },
              ]}
            />
          ),
        },
      ]}
    />
  );

  return (
    <Card title="水业务客户" bodyStyle={{ paddingTop: 16 }}>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 260 }}
          placeholder="用户名 / 姓名 / 手机号"
          onSearch={(value) => setFilters({ keyword: value })}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1600 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Drawer
        title={`客户水账户 - ${customer?.name || customer?.username || ''}`}
        width={980}
        open={!!detail}
        onClose={() => setDetail(null)}
      >
        {detailLoading && <div style={{ color: '#8c8c8c' }}>加载中...</div>}
        {detail && !detailLoading && (
          <>
            <Descriptions size="small" column={4} bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="用户名">{customer?.username}</Descriptions.Item>
              <Descriptions.Item label="姓名">{customer?.name || '-'}</Descriptions.Item>
              <Descriptions.Item label="手机号">{customer?.phone || '-'}</Descriptions.Item>
              <Descriptions.Item label="注册时间">{customer?.date_joined}</Descriptions.Item>
              <Descriptions.Item label="水票剩余">{customer?.remaining_buckets} 桶</Descriptions.Item>
              <Descriptions.Item label="押桶剩余">{customer?.deposit_remaining_buckets} 桶</Descriptions.Item>
              <Descriptions.Item label="已付押金">{amountText(customer?.deposit_paid_amount)}</Descriptions.Item>
              <Descriptions.Item label="押金余额">
                {detail.deposit_balance ?? 0} 桶
              </Descriptions.Item>
              <Descriptions.Item label="欠桶">{customer?.pending_debt_buckets} 桶</Descriptions.Item>
              <Descriptions.Item label="欠款">{amountText(customer?.pending_debt_amount)}</Descriptions.Item>
              <Descriptions.Item label="可用额度">{customer?.credit_available} 桶</Descriptions.Item>
              <Descriptions.Item label="最近配送">{customer?.last_delivery_at || '-'}</Descriptions.Item>
            </Descriptions>
            <TabsContent />
          </>
        )}
      </Drawer>
    </Card>
  );
};

export default WaterCustomers;