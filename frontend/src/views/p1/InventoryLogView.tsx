import React, { useState, useEffect } from 'react';
import { Table, Descriptions, Tag, Input, message, Select } from 'antd';
import { ordersP1Api } from '../../services/api';

const { Option } = Select;

const InventoryLogView: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ product_id: '', change_type: '' });

  const fetchData = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (filters.product_id) params.product_id = filters.product_id;
      if (filters.change_type) params.change_type = filters.change_type;
      const res = await ordersP1Api.listInventoryLogs(params);
      setLogs(res.results || []);
      setCount(res.count || 0);
      setPage(p);
    } catch (e) {
      message.error('加载库存日志失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const columns = [
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: 'SKU', dataIndex: 'sku_display', key: 'sku_display', render: (v: string) => v || '-' },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name', render: (v: string) => v || '-' },
    { title: '变动类型', dataIndex: 'change_type', key: 'change_type', render: (v: string, r: any) => <Tag color="blue">{r.change_type_display}</Tag> },
    { title: '变动数量', dataIndex: 'change_quantity', key: 'change_quantity', render: (v: number) => <Tag color={v >= 0 ? 'green' : 'red'}>{v >= 0 ? '+' : ''}{v}</Tag> },
    { title: '变动前', dataIndex: 'before_quantity', key: 'before_quantity' },
    { title: '变动后', dataIndex: 'after_quantity', key: 'after_quantity' },
    { title: '备注', dataIndex: 'reason', key: 'reason', ellipsis: true, render: (v: string) => v || '-' },
    { title: '时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <h2>库存日志</h2>
      <div style={{ marginBottom: 16, display: 'flex', gap: 16 }}>
        <Input placeholder="商品ID" style={{ width: 120 }} value={filters.product_id}
          onChange={e => setFilters({ ...filters, product_id: e.target.value })}
          onPressEnter={() => fetchData(1)} />
        <Select style={{ width: 140 }} placeholder="变动类型" value={filters.change_type || undefined}
          allowClear onChange={v => setFilters({ ...filters, change_type: v || '' })}
          onBlur={() => fetchData(1)}>
          <Option value="purchase">采购入库</Option>
          <Option value="sale">销售出库</Option>
          <Option value="return">退货入库</Option>
          <Option value="adjust">手动调整</Option>
          <Option value="aftersale">售后调整</Option>
          <Option value="lock">订单锁定</Option>
          <Option value="unlock">订单解锁</Option>
        </Select>
      </div>
      <Table columns={columns} dataSource={logs} rowKey="id" loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: fetchData }} />
    </div>
  );
};

export default InventoryLogView;
