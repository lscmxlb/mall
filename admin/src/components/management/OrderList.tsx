import React, { useState, useEffect, useMemo } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, DatePicker, Input, Select, Tooltip } from 'antd';
import {
  SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined, DownloadOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { orderApi } from '../../services/api';

const { RangePicker } = DatePicker;

interface Order {
  id: number;
  order_number: string;
  status: string;
  order_type: string;
  total_amount: string;
  discount_amount: string;
  final_amount: string;
  payment_method: string;
  parent_order_id?: number | null;
  is_sub_order?: boolean;
  sub_orders_count?: number;
  user: {
    id: number;
    username: string;
    email: string;
    first_name?: string;
    is_active?: boolean;
  } | null;
  receiver_name?: string;
  receiver_phone?: string;
  created_at: string;
  updated_at: string;
}

const STATUS_OPTIONS = [
  { value: '', label: '全部状态' },
  { value: 'pending', label: '待处理' },
  { value: 'confirmed', label: '已确认' },
  { value: 'shipped', label: '已发货' },
  { value: 'delivered', label: '已送达' },
  { value: 'cancelled', label: '已取消' },
  { value: 'refunded', label: '已退款' },
];

const STATUS_META: Record<string, { label: string; color: string }> = {
  pending: { label: '待处理', color: 'warning' },
  confirmed: { label: '已确认', color: 'processing' },
  shipped: { label: '已发货', color: 'geekblue' },
  delivered: { label: '已送达', color: 'success' },
  cancelled: { label: '已取消', color: 'error' },
  refunded: { label: '已退款', color: 'purple' },
};

const OrderList: React.FC = () => {
  const navigate = useNavigate();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 10,
    total: 0,
  });
  const [filters, setFilters] = useState({
    order_number: '',
    user: '',
    status: '',
    minAmount: '',
    maxAmount: '',
    startDate: '',
    endDate: '',
  });

  // 获取订单列表
  const fetchOrders = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const params: any = {
        page,
        page_size: pageSize,
      };

      if (filters.order_number) params.order_number = filters.order_number;
      if (filters.user) params.user = filters.user;
      if (filters.status) params.status = filters.status;
      if (filters.minAmount) params.min_amount = filters.minAmount;
      if (filters.maxAmount) params.max_amount = filters.maxAmount;
      if (filters.startDate) params.start_date = filters.startDate;
      if (filters.endDate) params.end_date = filters.endDate;

      const response = await orderApi.list(params);
      setOrders(response.data.results || []);
      setPagination({
        current: page,
        pageSize,
        total: response.data.count || 0,
      });
    } catch (error) {
      console.error('获取订单列表失败:', error);
      message.error('获取订单列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 删除订单
  const handleDelete = async (id: number) => {
    try {
      await orderApi.delete(id);
      message.success('订单删除成功');
      fetchOrders(pagination.current, pagination.pageSize);
    } catch (error) {
      console.error('删除订单失败:', error);
      message.error('删除订单失败');
    }
  };

  // 搜索处理
  const handleSearch = () => {
    fetchOrders(1, pagination.pageSize);
  };

  // 重置搜索
  const handleReset = () => {
    setFilters({
      order_number: '',
      user: '',
      status: '',
      minAmount: '',
      maxAmount: '',
      startDate: '',
      endDate: '',
    });
    fetchOrders(1, pagination.pageSize);
  };

  // 分页变化
  const handleTableChange = (pagination: any) => {
    fetchOrders(pagination.current, pagination.pageSize);
  };

  // 状态标签
  const getStatusTag = (status: string) => {
    const meta = STATUS_META[status];
    return <Tag color={meta?.color || 'default'}>{meta?.label || status}</Tag>;
  };

  // 订单类型标签
  const getOrderTypeTag = (orderType: string) => {
    switch (orderType) {
      case 'product':
        return <Tag color="blue">产品订单</Tag>;
      case 'service':
        return <Tag color="volcano">服务订单</Tag>;
      case 'subscription':
        return <Tag color="magenta">订阅订单</Tag>;
      default:
        return <Tag>{orderType}</Tag>;
    }
  };

  // 当前页各状态数量
  const statusSummary = useMemo(() => {
    const counts = new Map<string, number>();
    orders.forEach((order) => counts.set(order.status, (counts.get(order.status) || 0) + 1));
    return STATUS_OPTIONS.filter((opt) => opt.value).map((opt) => ({
      key: opt.value,
      label: opt.label,
      color: STATUS_META[opt.value]?.color,
      count: counts.get(opt.value) || 0,
    }));
  }, [orders]);

  // 列表列配置
  const columns = [
    {
      title: '订单号',
      dataIndex: 'order_number',
      key: 'order_number',
      render: (text: string, record: Order) => (
        <a className="mono" onClick={() => navigate(`/orders/${record.id}`)}>{text}</a>
      ),
    },
    {
      title: '客户',
      key: 'customer',
      render: (_: any, record: Order) => (
        <div>
          <div>{record.user?.username || record.receiver_name || '-'}</div>
          <div className="text-3" style={{ fontSize: 11.5 }}>{record.user?.email || record.receiver_phone || '-'}</div>
        </div>
      ),
    },
    {
      title: '渠道',
      dataIndex: 'channel_name',
      key: 'channel_name',
      render: (name: string, record: any) => (
        <Tag color="purple">{name || record.channel_code || '-'}</Tag>
      ),
    },
    {
      title: '拆单',
      key: 'split',
      render: (_: any, record: Order) => {
        if (record.is_sub_order) {
          return <Tag color="gold">子单</Tag>;
        }
        if (record.sub_orders_count && record.sub_orders_count > 0) {
          return <Tag color="blue">{record.sub_orders_count} 子单</Tag>;
        }
        return '-';
      },
    },
    {
      title: '类型',
      dataIndex: 'order_type',
      key: 'order_type',
      render: getOrderTypeTag,
    },
    {
      title: '商品数',
      dataIndex: 'items_count',
      key: 'items_count',
      align: 'right' as const,
      render: (count: number) => count ?? '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: getStatusTag,
    },
    {
      title: '总金额',
      dataIndex: 'total_amount',
      key: 'total_amount',
      align: 'right' as const,
      render: (amount: string) => `¥${amount}`,
    },
    {
      title: '实付金额',
      dataIndex: 'final_amount',
      key: 'final_amount',
      align: 'right' as const,
      render: (amount: string) => <b>¥{amount}</b>,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => (date ? new Date(date).toLocaleDateString() : '-'),
    },
    {
      title: '操作',
      key: 'action',
      width: 140,
      render: (_: any, record: Order) => (
        <Space size="middle">
          <Button
            icon={<EditOutlined />}
            size="small"
            type="link"
            onClick={() => navigate(`/orders/${record.id}/edit`)}
          >
            查看
          </Button>
          {/* 订单通常不直接删除，保留删除按钮但禁用 */}
          <Popconfirm
            title="确定要删除此订单吗？"
            onConfirm={() => handleDelete(record.id)}
            okText="是"
            cancelText="否"
          >
            <Tooltip title="订单不支持直接删除">
              <Button icon={<DeleteOutlined />} size="small" danger disabled>
                删除
              </Button>
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  useEffect(() => {
    fetchOrders();
  }, []);

  return (
    <div>
      <div className="page-head">
        <div>
          <h1>订单管理</h1>
          <p className="page-desc">
            共 {pagination.total} 笔订单 · 支持按订单号、客户、状态、金额与时间范围检索
          </p>
        </div>
        <div className="page-actions">
          <Button icon={<DownloadOutlined />}>导出</Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => navigate('/orders/create')}
          >
            新建订单
          </Button>
        </div>
      </div>

      <div className="stat-strip">
        {statusSummary.map((item) => (
          <div className="stat-chip" key={item.key}>
            <div className="s-label">
              <Tag color={item.color} style={{ marginInlineEnd: 0 }}>{item.label}</Tag>
            </div>
            <div className="s-value">{item.count}</div>
            <div className="s-foot">当前页（每页 {pagination.pageSize} 条）</div>
          </div>
        ))}
      </div>

      {/* 搜索区域 */}
      <div className="filter-bar">
        <div className="field">
          <label>订单号</label>
          <Input
            allowClear
            value={filters.order_number}
            onChange={(e) => setFilters({ ...filters, order_number: e.target.value })}
            placeholder="请输入订单号"
            style={{ width: 200 }}
            onPressEnter={handleSearch}
          />
        </div>
        <div className="field">
          <label>客户</label>
          <Input
            allowClear
            value={filters.user}
            onChange={(e) => setFilters({ ...filters, user: e.target.value })}
            placeholder="用户名或邮箱"
            style={{ width: 200 }}
            onPressEnter={handleSearch}
          />
        </div>
        <div className="field">
          <label>状态</label>
          <Select
            value={filters.status || undefined}
            onChange={(value) => setFilters({ ...filters, status: value ?? '' })}
            options={STATUS_OPTIONS}
            style={{ width: 140 }}
          />
        </div>
        <div className="field">
          <label>金额范围</label>
          <Space.Compact>
            <Input
              value={filters.minAmount}
              onChange={(e) => setFilters({ ...filters, minAmount: e.target.value })}
              placeholder="最低金额"
              style={{ width: 110 }}
              onPressEnter={handleSearch}
            />
            <Input
              value={filters.maxAmount}
              onChange={(e) => setFilters({ ...filters, maxAmount: e.target.value })}
              placeholder="最高金额"
              style={{ width: 110 }}
              onPressEnter={handleSearch}
            />
          </Space.Compact>
        </div>
        <div className="field">
          <label>时间范围</label>
          <RangePicker
            onChange={(dates) => {
              if (dates && dates[0] && dates[1]) {
                setFilters({
                  ...filters,
                  startDate: dates[0].toISOString().split('T')[0],
                  endDate: dates[1].toISOString().split('T')[0],
                });
              }
            }}
          />
        </div>
        <Button type="primary" icon={<SearchOutlined />} onClick={handleSearch}>查询</Button>
        <Button onClick={handleReset}>重置</Button>
      </div>

      {/* 订单列表 */}
      <div className="table-card">
        <div className="table-toolbar">
          <span className="t-title">订单列表</span>
          <span className="t-sub">当前第 {pagination.current} 页</span>
          <div className="right">
            <Button size="small" icon={<ReloadOutlined />} onClick={() => fetchOrders(pagination.current, pagination.pageSize)}>
              刷新
            </Button>
          </div>
        </div>
        <Table
          columns={columns}
          dataSource={orders}
          loading={loading}
          pagination={{
            current: pagination.current,
            pageSize: pagination.pageSize,
            total: pagination.total,
            showTotal: (total: number) => `共 ${total} 条记录`,
          }}
          onChange={handleTableChange}
          rowKey="id"
          size="middle"
          scroll={{ x: 1200 }}
        />
      </div>
    </div>
  );
};

export default OrderList;
