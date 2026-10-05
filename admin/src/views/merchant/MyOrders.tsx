import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Tag, Select, Input, Modal, Popconfirm } from 'antd';
import { CheckOutlined, TruckOutlined } from '@ant-design/icons';
import { merchantConsoleApi } from '../../services/merchantConsoleApi';
import { hasPermissionKey } from '../../utils/permissions';

const orderStatusColors: Record<string, string> = {
  pending: 'orange', confirmed: 'blue', shipped: 'cyan', delivered: 'green',
  cancelled: 'default', refunded: 'red',
};

const MyOrders: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ status: '', search: '' });
  const [shipTarget, setShipTarget] = useState<any>(null);
  const [shipRemark, setShipRemark] = useState('');
  const [shipping, setShipping] = useState(false);

  const canConfirm = hasPermissionKey('merchant:order:confirm');
  const canShip = hasPermissionKey('merchant:order:ship');

  const fetchData = async (page = 1, pageSize = 10, override?: typeof filters) => {
    const f = override ?? filters;
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (f.status) params.status = f.status;
      if (f.search) params.search = f.search;
      const res = await merchantConsoleApi.orders(params);
      const payload = res?.data ?? res;
      setData(Array.isArray(payload?.results) ? payload.results : []);
      setPagination({ current: page, pageSize, total: payload?.count ?? 0 });
    } catch (e: any) {
      message.error(e?.message || '获取订单列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleConfirm = async (id: number) => {
    try {
      await merchantConsoleApi.confirmOrder(id);
      message.success('订单已确认');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '确认订单失败');
    }
  };

  const handleShip = async () => {
    if (!shipTarget) return;
    setShipping(true);
    try {
      await merchantConsoleApi.shipOrder(shipTarget.id, shipRemark || undefined);
      message.success('订单已发货');
      setShipTarget(null);
      setShipRemark('');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '发货失败');
    } finally {
      setShipping(false);
    }
  };

  const columns = [
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '渠道', dataIndex: 'channel_name', key: 'channel_name', width: 100 },
    {
      title: '类型', key: 'order_type', width: 90,
      render: (_: any, r: any) => r.is_sub_order ? <Tag color="purple">子单</Tag> : <Tag>主单</Tag>,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (v: string, r: any) => <Tag color={orderStatusColors[v]}>{r.status_display || v}</Tag>,
    },
    { title: '商品数', dataIndex: 'items_count', key: 'items_count', width: 80 },
    { title: '实付金额', dataIndex: 'final_amount', key: 'final_amount', width: 110, render: (v: string) => `¥${v}` },
    {
      title: '下单时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => v ? new Date(v).toLocaleString() : '-',
    },
    {
      title: '操作', key: 'action', width: 160,
      render: (_: any, r: any) => (
        <Space>
          {r.status === 'pending' && canConfirm && (
            <Popconfirm title="确定确认此订单？" onConfirm={() => handleConfirm(r.id)}>
              <Button type="link" size="small" icon={<CheckOutlined />}>确认订单</Button>
            </Popconfirm>
          )}
          {r.status === 'confirmed' && canShip && (
            <Button type="link" size="small" icon={<TruckOutlined />}
              onClick={() => { setShipTarget(r); setShipRemark(''); }}>发货</Button>
          )}
          {!((r.status === 'pending' && canConfirm) || (r.status === 'confirmed' && canShip)) && (
            <span style={{ color: '#999' }}>-</span>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Space wrap>
          <span>我的订单</span>
          <Select style={{ width: 120 }} placeholder="状态" allowClear value={filters.status || undefined}
            onChange={v => { const next = { ...filters, status: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="pending">待确认</Select.Option>
            <Select.Option value="confirmed">已确认</Select.Option>
            <Select.Option value="shipped">已发货</Select.Option>
            <Select.Option value="delivered">已送达</Select.Option>
            <Select.Option value="cancelled">已取消</Select.Option>
            <Select.Option value="refunded">已退款</Select.Option>
          </Select>
          <Input.Search style={{ width: 220 }} placeholder="订单号" allowClear
            onSearch={v => { const next = { ...filters, search: v }; setFilters(next); fetchData(1, pagination.pageSize, next); }} />
        </Space>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
      <Modal title={`发货（${shipTarget?.order_number || ''}）`} open={!!shipTarget}
        onOk={handleShip} onCancel={() => { setShipTarget(null); setShipRemark(''); }}
        confirmLoading={shipping} okText="确认发货" cancelText="取消">
        <div style={{ marginTop: 16 }}>
          <label style={{ display: 'block', marginBottom: 8 }}>发货备注（可选）：</label>
          <Input value={shipRemark} onChange={e => setShipRemark(e.target.value)} placeholder="如：快递单号 / 物流信息" />
        </div>
      </Modal>
    </div>
  );
};

export default MyOrders;
