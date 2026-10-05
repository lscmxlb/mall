import React, { useState, useEffect } from 'react';
import { Table, Space, Select, message, Tag, Input } from 'antd';
import { useNavigate } from 'react-router-dom';
import { settlementApi } from '../../services/settlementApi';
import { merchantApi } from '../../services/merchantApi';

const typeColors: Record<string, string> = { sale: 'green', refund: 'red' };
const typeLabels: Record<string, string> = { sale: '销售', refund: '退款冲销' };

const signedMoney = (v: string) => (
  <span style={{ color: Number(v) >= 0 ? '#52c41a' : '#ff4d4f' }}>¥{v}</span>
);

const TransactionList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<any[]>([]);
  const [merchants, setMerchants] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20, total: 0 });
  const [filters, setFilters] = useState<{ type: string; merchant?: number; settled: string; order_number: string }>(
    { type: '', merchant: undefined, settled: '', order_number: '' });

  const fetchData = async (page = 1, pageSize = 20, override?: typeof filters) => {
    const f = override ?? filters;
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (f.type) params.type = f.type;
      if (f.merchant) params.merchant = f.merchant;
      if (f.settled) params.settled = f.settled;
      if (f.order_number) params.order_number = f.order_number;
      const res = await settlementApi.transactions(params);
      const list = res?.data?.results ?? res?.data ?? res?.results ?? [];
      setData(Array.isArray(list) ? list : []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch {
      message.error('获取台账流水失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchMerchants = async () => {
    try {
      const res = await merchantApi.list({ page_size: 200 });
      const list = res?.data?.results ?? res?.data ?? res?.results ?? [];
      setMerchants(Array.isArray(list) ? list : []);
    } catch {
      // 入驻商下拉失败不阻塞列表
    }
  };

  useEffect(() => { fetchData(); fetchMerchants(); }, []);

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '商户', dataIndex: 'merchant_name', key: 'merchant_name' },
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '类型', dataIndex: 'type', key: 'type', render: (v: string) => <Tag color={typeColors[v]}>{typeLabels[v] || v}</Tag> },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: signedMoney },
    { title: '平台佣金', dataIndex: 'commission', key: 'commission', render: signedMoney },
    { title: '费率快照', dataIndex: 'rate_snapshot', key: 'rate_snapshot', render: (v: string) => `${(Number(v) * 100).toFixed(2)}%` },
    {
      title: '结算单', dataIndex: 'settlement_number', key: 'settlement_number',
      render: (v: string, r: any) => v
        ? <a onClick={() => navigate(`/settlement/${r.settlement}`)}>{v}</a>
        : <Tag>未结算</Tag>,
    },
    { title: '说明', dataIndex: 'description', key: 'description', ellipsis: true },
    { title: '记账时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space wrap>
          <span>结算台账流水</span>
          <Select style={{ width: 120 }} placeholder="类型" allowClear value={filters.type || undefined}
            onChange={v => { const next = { ...filters, type: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="sale">销售</Select.Option>
            <Select.Option value="refund">退款冲销</Select.Option>
          </Select>
          <Select style={{ width: 200 }} placeholder="入驻商" allowClear showSearch optionFilterProp="label"
            value={filters.merchant} onChange={v => { const next = { ...filters, merchant: v }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            {merchants.map(m => <Select.Option key={m.id} value={m.id} label={m.name}>{m.name}</Select.Option>)}
          </Select>
          <Select style={{ width: 120 }} placeholder="结算状态" allowClear value={filters.settled || undefined}
            onChange={v => { const next = { ...filters, settled: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="true">已结算</Select.Option>
            <Select.Option value="false">未结算</Select.Option>
          </Select>
          <Input.Search style={{ width: 220 }} placeholder="按订单号搜索" allowClear
            onSearch={v => { const next = { ...filters, order_number: v }; setFilters(next); fetchData(1, pagination.pageSize, next); }} />
        </Space>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
    </div>
  );
};

export default TransactionList;
