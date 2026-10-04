import React, { useState, useEffect } from 'react';
import { Table, Tag, Input, message, Select } from 'antd';
import { ordersP1Api } from '../../services/api';

const { Option } = Select;

const BIZ_TYPES: { value: string; label: string }[] = [
  { value: 'opening', label: '期初建账' },
  { value: 'purchase_in', label: '采购入库' },
  { value: 'sale_lock', label: '销售锁定' },
  { value: 'sale_unlock', label: '取消释放' },
  { value: 'sale_out', label: '销售出库' },
  { value: 'refund_in', label: '退货入库' },
  { value: 'adjust', label: '手动调整' },
  { value: 'transfer_in', label: '调拨入' },
  { value: 'transfer_out', label: '调拨出' },
];

const InventoryLogView: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ product_id: '', biz_type: '' });

  const fetchData = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (filters.product_id) params.product_id = filters.product_id;
      if (filters.biz_type) params.biz_type = filters.biz_type;
      const res = await ordersP1Api.listInventoryLogs(params);
      setLogs(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e) {
      message.error('加载库存流水失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const columns = [
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: 'SKU编码', dataIndex: 'sku_code', key: 'sku_code', render: (v: string) => v || '-' },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name', render: (v: string) => v || '-' },
    { title: '业务类型', dataIndex: 'biz_type', key: 'biz_type', render: (v: string, r: any) => <Tag color="blue">{r.biz_type_display || v}</Tag> },
    { title: '数量变动', dataIndex: 'quantity', key: 'quantity', render: (v: number) => v ? <Tag color={v >= 0 ? 'green' : 'red'}>{v >= 0 ? '+' : ''}{v}</Tag> : '-' },
    { title: '锁定变动', dataIndex: 'locked_quantity', key: 'locked_quantity', render: (v: number) => v ? <Tag color={v >= 0 ? 'orange' : 'default'}>{v >= 0 ? '+' : ''}{v}</Tag> : '-' },
    { title: '变动前', dataIndex: 'before_quantity', key: 'before_quantity' },
    { title: '变动后', dataIndex: 'after_quantity', key: 'after_quantity' },
    { title: '来源单据', dataIndex: 'biz_ref', key: 'biz_ref', render: (v: string) => v || '-' },
    { title: '备注', dataIndex: 'remark', key: 'remark', ellipsis: true, render: (v: string) => v || '-' },
    { title: '时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <h2>库存流水</h2>
      <div style={{ marginBottom: 16, display: 'flex', gap: 16 }}>
        <Input placeholder="商品ID" style={{ width: 120 }} value={filters.product_id}
          onChange={e => setFilters({ ...filters, product_id: e.target.value })}
          onPressEnter={() => fetchData(1)} />
        <Select style={{ width: 160 }} placeholder="业务类型" value={filters.biz_type || undefined}
          allowClear onChange={v => setFilters({ ...filters, biz_type: v || '' })}
          onBlur={() => fetchData(1)}>
          {BIZ_TYPES.map(t => (
            <Option key={t.value} value={t.value}>{t.label}</Option>
          ))}
        </Select>
      </div>
      <Table columns={columns} dataSource={logs} rowKey="id" loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: fetchData }} />
    </div>
  );
};

export default InventoryLogView;
