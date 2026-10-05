import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Tag, Select, Descriptions, Modal } from 'antd';
import { merchantConsoleApi } from '../../services/merchantConsoleApi';

const statusColors: Record<string, string> = { pending: 'orange', confirmed: 'blue', paid: 'green' };
const statusLabels: Record<string, string> = { pending: '待确认', confirmed: '已确认', paid: '已打款' };

const MySettlements: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [statusFilter, setStatusFilter] = useState('');
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const fetchData = async (page = 1, pageSize = 10, status?: string) => {
    const s = status ?? statusFilter;
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (s) params.status = s;
      const res = await merchantConsoleApi.settlements(params);
      const payload = res?.data ?? res;
      setData(Array.isArray(payload?.results) ? payload.results : []);
      setPagination({ current: page, pageSize, total: payload?.count ?? 0 });
    } catch (e: any) {
      message.error(e?.message || '获取结算单列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const openDetail = async (id: number) => {
    setDetailLoading(true);
    setDetail({ id });
    try {
      const res = await merchantConsoleApi.settlementDetail(id);
      setDetail(res?.data ?? res);
    } catch (e: any) {
      message.error(e?.message || '获取结算单详情失败');
      setDetail(null);
    } finally {
      setDetailLoading(false);
    }
  };

  const columns = [
    { title: '结算单号', dataIndex: 'number', key: 'number', render: (v: string, r: any) => <a onClick={() => openDetail(r.id)}>{v}</a> },
    { title: '周期', key: 'period', render: (_: any, r: any) => `${r.period_start} ~ ${r.period_end}` },
    { title: '销售额', dataIndex: 'total_sales', key: 'total_sales', render: (v: string) => `¥${v}` },
    { title: '平台抽佣', dataIndex: 'platform_commission', key: 'platform_commission', render: (v: string) => `¥${v}` },
    { title: '退款金额', dataIndex: 'refund_amount', key: 'refund_amount', render: (v: string) => `¥${v}` },
    {
      title: '结算金额', dataIndex: 'settlement_amount', key: 'settlement_amount',
      render: (v: string) => <strong style={{ color: Number(v) >= 0 ? '#52c41a' : '#ff4d4f' }}>¥{v}</strong>,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag color={statusColors[v]}>{statusLabels[v] || v}</Tag>,
    },
    {
      title: '操作', key: 'action',
      render: (_: any, r: any) => <Button type="link" size="small" onClick={() => openDetail(r.id)}>详情</Button>,
    },
  ];

  const entryColumns = [
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    {
      title: '类型', dataIndex: 'type_label', key: 'type',
      render: (v: string, r: any) => <Tag color={r.type === 'sale' ? 'green' : 'red'}>{v}</Tag>,
    },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
    { title: '平台佣金', dataIndex: 'commission', key: 'commission', render: (v: string) => `¥${v}` },
    {
      title: '费率', dataIndex: 'rate_snapshot', key: 'rate_snapshot',
      render: (v: string) => `${(Number(v) * 100).toFixed(2)}%`,
    },
    { title: '描述', dataIndex: 'description', key: 'description' },
    {
      title: '记账时间', dataIndex: 'created_at', key: 'created_at',
      render: (v: string) => v ? new Date(v).toLocaleString() : '-',
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Space wrap>
          <span>我的结算单</span>
          <Select style={{ width: 120 }} placeholder="状态" allowClear value={statusFilter || undefined}
            onChange={v => { const next = v || ''; setStatusFilter(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="pending">待确认</Select.Option>
            <Select.Option value="confirmed">已确认</Select.Option>
            <Select.Option value="paid">已打款</Select.Option>
          </Select>
        </Space>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
      <Modal title={`结算单 ${detail?.number || ''}`} open={!!detail} onCancel={() => setDetail(null)} footer={null} width={860}>
        <Descriptions bordered column={2} size="small" style={{ marginBottom: 16 }}>
          <Descriptions.Item label="周期">{detail?.period_start} ~ {detail?.period_end}</Descriptions.Item>
          <Descriptions.Item label="状态">
            {detail?.status && <Tag color={statusColors[detail.status]}>{statusLabels[detail.status] || detail.status}</Tag>}
          </Descriptions.Item>
          <Descriptions.Item label="销售额">¥{detail?.total_sales ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="平台抽佣">¥{detail?.platform_commission ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="退款金额">¥{detail?.refund_amount ?? '-'}</Descriptions.Item>
          <Descriptions.Item label="结算金额"><strong>¥{detail?.settlement_amount ?? '-'}</strong></Descriptions.Item>
          <Descriptions.Item label="确认时间">{detail?.confirmed_at ? new Date(detail.confirmed_at).toLocaleString() : '-'}</Descriptions.Item>
          <Descriptions.Item label="打款时间">{detail?.paid_at ? new Date(detail.paid_at).toLocaleString() : '-'}</Descriptions.Item>
          {detail?.notes && <Descriptions.Item label="备注" span={2}>{detail.notes}</Descriptions.Item>}
        </Descriptions>
        <h4>结算台账</h4>
        <Table columns={entryColumns} dataSource={detail?.entries || []} loading={detailLoading} rowKey="id" size="small"
          pagination={false} />
      </Modal>
    </div>
  );
};

export default MySettlements;
