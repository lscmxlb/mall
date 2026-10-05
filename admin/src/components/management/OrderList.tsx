import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, DatePicker, Input } from 'antd';
import { SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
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
  };
  created_at: string;
  updated_at: string;
}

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
    switch (status) {
      case 'pending':
        return <Tag color="blue">待处理</Tag>;
      case 'confirmed':
        return <Tag color="cyan">已确认</Tag>;
      case 'shipped':
        return <Tag color="orange">已发货</Tag>;
      case 'delivered':
        return <Tag color="green">已送达</Tag>;
      case 'cancelled':
        return <Tag color="red">已取消</Tag>;
      case 'refunded':
        return <Tag color="purple">已退款</Tag>;
      default:
        return <Tag>{status}</Tag>;
    }
  };

  // 订单类型标签
  const getOrderTypeTag = (orderType: string) => {
    switch (orderType) {
      case 'product':
        return <Tag color="geekblue">产品订单</Tag>;
      case 'service':
        return <Tag color="volcano">服务订单</Tag>;
      case 'subscription':
        return <Tag color="magenta">订阅订单</Tag>;
      default:
        return <Tag>{orderType}</Tag>;
    }
  };

  // 列表列配置
  const columns = [
    {
      title: '订单号',
      dataIndex: 'order_number',
      key: 'order_number',
      render: (text: string, record: Order) => (
        <a onClick={() => navigate(`/orders/${record.id}`)}>{text}</a>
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
      render: (amount: string) => `¥${amount}`,
    },
    {
      title: '实付金额',
      dataIndex: 'final_amount',
      key: 'final_amount',
      render: (amount: string) => `¥${amount}`,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => date ? new Date(date).toLocaleDateString() : '-',
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: Order) => (
        <Space size="middle">
          <Button 
            icon={<EditOutlined />} 
            size="small"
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
            <Button icon={<DeleteOutlined />} size="small" danger disabled>
              删除
            </Button>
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
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>订单管理</h2>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => navigate('/orders/create')}
        >
          新建订单
        </Button>
      </div>

      {/* 搜索区域 */}
      <div style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>订单号:</span>
            <Input
              value={filters.order_number}
              onChange={(e) => setFilters({...filters, order_number: e.target.value})}
              placeholder="请输入订单号"
              style={{ width: 200 }}
            />
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>用户:</span>
            <Input
              value={filters.user}
              onChange={(e) => setFilters({...filters, user: e.target.value})}
              placeholder="请输入用户名或邮箱"
              style={{ width: 200 }}
            />
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>状态:</span>
            <select
              value={filters.status}
              onChange={(e) => setFilters({...filters, status: e.target.value})}
              style={{ width: 120, padding: '4px 8px', border: '1px solid #d9d9d9', borderRadius: 4 }}
            >
              <option value="">全部</option>
              <option value="pending">待处理</option>
              <option value="confirmed">已确认</option>
              <option value="shipped">已发货</option>
              <option value="delivered">已送达</option>
              <option value="cancelled">已取消</option>
              <option value="refunded">已退款</option>
            </select>
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>金额范围:</span>
            <Space.Compact>
              <Input
                value={filters.minAmount}
                onChange={(e) => setFilters({...filters, minAmount: e.target.value})}
                placeholder="最低金额"
                style={{ width: 100 }}
                type="number"
              />
              <Input
                value={filters.maxAmount}
                onChange={(e) => setFilters({...filters, maxAmount: e.target.value})}
                placeholder="最高金额"
                style={{ width: 100 }}
                type="number"
              />
            </Space.Compact>
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>时间范围:</span>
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
          <div>
            <Button onClick={handleSearch} icon={<SearchOutlined />}>搜索</Button>
            <Button onClick={handleReset} style={{ marginLeft: 8 }}>重置</Button>
          </div>
        </div>
      </div>

      {/* 订单列表 */}
      <Table
        columns={columns}
        dataSource={orders}
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showTotal: (total: number) => `共 ${total} 条`,
        }}
        onChange={handleTableChange}
        rowKey="id"
      />
    </div>
  );
};

export default OrderList;