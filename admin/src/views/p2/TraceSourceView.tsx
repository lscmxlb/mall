import React, { useState, useEffect } from 'react';
import { Table, Input, message, Popconfirm, Button, Tag, Select } from 'antd';
import { ordersP2Api } from '../../services/api';

const { Option } = Select;

const TraceSourceView: React.FC = () => {
  const [traces, setTraces] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [sourceType, setSourceType] = useState<string>();

  const fetchData = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (sourceType) params.source_type = sourceType;
      const res = await ordersP2Api.listTraceSources(params);
      setTraces(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e) {
      message.error('加载溯源数据失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const columns = [
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '来源类型', dataIndex: 'source_type_display', key: 'source_type_display', render: (v: string) => <Tag color="blue">{v}</Tag> },
    { title: '来源名称', dataIndex: 'source_name', key: 'source_name', render: (v: string) => v || '-' },
    { title: '活动ID', dataIndex: 'campaign_id', key: 'campaign_id', render: (v: string) => v || '-' },
    { title: 'UTM来源', dataIndex: 'utm_source', key: 'utm_source', render: (v: string) => v || '-' },
    { title: '记录时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <h2>订单溯源</h2>
      <div style={{ marginBottom: 16 }}>
        来源筛选: <Select style={{ width: 140 }} placeholder="来源类型" value={sourceType || undefined}
          allowClear onChange={v => setSourceType(v || '')} onBlur={() => fetchData(1)}>
          <Option value="organic">自然流量</Option>
          <Option value="search">搜索</Option>
          <Option value="ad">广告</Option>
          <Option value="share">分享</Option>
          <Option value="coupon">优惠券</Option>
          <Option value="affiliate">推广链接</Option>
          <Option value="qr_code">二维码</Option>
        </Select>
      </div>
      <Table columns={columns} dataSource={traces} rowKey="id" loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: fetchData }} />
    </div>
  );
};

export default TraceSourceView;
