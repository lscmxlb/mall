import React, { useState, useEffect } from 'react';
import { Table, Space, Select, message, Tag } from 'antd';
import { settlementApi } from '../../services/settlementApi';

const typeColors: Record<string, string> = { income: 'green', commission: 'orange', refund: 'red', payout: 'blue' };
const typeLabels: Record<string, string> = { income: '收入', commission: '抽佣', refund: '退款', payout: '打款' };

const TransactionList: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 20, total: 0 });
  const [filters, setFilters] = useState({ type: '', merchant: '' });

  const fetchData = async (page = 1, pageSize = 20) => {
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (filters.type) params.type = filters.type;
      if (filters.merchant) params.merchant = filters.merchant;
      const res = await settlementApi.transactions(params);
      const list = res?.data?.results ?? res?.data ?? res?.results ?? [];
      setData(Array.isArray(list) ? list : []);
      setPagination({ current: page, pageSize, total: res?.data?.count ?? res?.count ?? 0 });
    } catch {
      message.error('获取交易流水失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '商户', dataIndex: 'merchant_name', key: 'merchant_name' },
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '类型', dataIndex: 'type', key: 'type', render: (v: string) => <Tag color={typeColors[v]}>{typeLabels[v]}</Tag> },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => <span style={{ color: Number(v) >= 0 ? '#52c41a' : '#ff4d4f' }}>¥{v}</span> },
    { title: '余额', dataIndex: 'balance', key: 'balance', render: (v: string) => `¥${v}` },
    { title: '说明', dataIndex: 'description', key: 'description', ellipsis: true },
    { title: '时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Space>
          <span>交易流水</span>
          <Select style={{ width: 120 }} placeholder="类型" allowClear value={filters.type} onChange={v => { setFilters({ ...filters, type: v || '' }); fetchData(1, pagination.pageSize); }}>
            <Select.Option value="income">收入</Select.Option>
            <Select.Option value="commission">抽佣</Select.Option>
            <Select.Option value="refund">退款</Select.Option>
            <Select.Option value="payout">打款</Select.Option>
          </Select>
        </Space>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
    </div>
  );
};

export default TransactionList;
