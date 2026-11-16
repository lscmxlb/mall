import React, { useState, useEffect } from 'react';
import { Table, Input, Select, message, Tag } from 'antd';
import { ordersP1Api } from '../../services/api';

const { Option } = Select;

const PayRequestLogView: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ order_id: '', status: '' });

  const fetchData = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (filters.order_id) params.order_id = filters.order_id;
      if (filters.status) params.status = filters.status;
      const res = await ordersP1Api.listPayRequests(params);
      setLogs(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e) {
      message.error('加载支付日志失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const columns = [
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '请求ID', dataIndex: 'request_id', key: 'request_id', ellipsis: true },
    { title: '支付方式', dataIndex: 'payment_method_display', key: 'payment_method_display' },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => {
      const colorMap: Record<string, string> = { pending: 'orange', success: 'green', failed: 'red', cancelled: 'default', timeout: 'purple' };
      return <Tag color={colorMap[v] || 'default'}>{v}</Tag>;
    }},
    { title: '错误信息', dataIndex: 'error_msg', key: 'error_msg', ellipsis: true, render: (v: string) => v || '-' },
    { title: '请求时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <h2>支付请求日志</h2>
      <div style={{ marginBottom: 16, display: 'flex', gap: 16 }}>
        <Input placeholder="订单号" style={{ width: 200 }} value={filters.order_id}
          onChange={e => setFilters({ ...filters, order_id: e.target.value })}
          onPressEnter={() => fetchData(1)} />
        <Select style={{ width: 140 }} placeholder="状态" value={filters.status || undefined}
          allowClear onChange={v => setFilters({ ...filters, status: v || '' })}
          onBlur={() => fetchData(1)}>
          <Option value="pending">待处理</Option>
          <Option value="success">支付成功</Option>
          <Option value="failed">支付失败</Option>
          <Option value="cancelled">已取消</Option>
          <Option value="timeout">超时</Option>
        </Select>
      </div>
      <Table columns={columns} dataSource={logs} rowKey="id" loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: fetchData }} />
    </div>
  );
};

export default PayRequestLogView;
