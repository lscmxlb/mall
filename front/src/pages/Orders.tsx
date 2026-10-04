import React, { useState, useEffect } from 'react';
import { Tabs, Loading, Button } from 'antd-mobile';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { orderApi, getStatusLabel, type Order } from '../api/order';
import EmptyState from '../components/EmptyState';

const statusTabs = [
  { key: '', title: '全部' },
  { key: 'pending', title: '待付款' },
  { key: 'confirmed', title: '已确认' },
  { key: 'shipped', title: '已发货' },
  { key: 'delivered', title: '已送达' },
  { key: 'cancelled', title: '已取消' },
  { key: 'refunded', title: '已退款' },
];

export default function OrdersPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialStatus = searchParams.get('status') || '';
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState(initialStatus);

  useEffect(() => {
    loadOrders(initialStatus);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadOrders = async (s: string) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: 1, page_size: 20 };
      if (s) params.status = s;
      const res = await orderApi.getList(params);
      setOrders(res.results || []);
    } catch {
      setOrders([]);
    }
    setLoading(false);
  };

  const handleCancel = async (id: number) => {
    try {
      await orderApi.cancel(id);
      loadOrders(status);
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleConfirm = async (id: number) => {
    try {
      await orderApi.confirm(id);
      loadOrders(status);
    } catch (err: any) {
      alert(err.message);
    }
  };

  return (
    <div className="h5-page h5-orders">
      <div className="h5-orders-header">我的订单</div>

      <Tabs
        activeKey={status}
        onChange={setStatus}
        activeLineMode="fixed"
      >
        {statusTabs.map((t) => (
          <Tabs.Tab title={t.title} key={t.key} />
        ))}
      </Tabs>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Loading /></div>
      ) : orders.length === 0 ? (
        <EmptyState description="暂无订单" />
      ) : (
        <div className="h5-orders-list">
          {orders.map((order) => (
            <div key={order.id} className="h5-order-card" onClick={() => navigate(`/h5/orders/${order.id}`)}>
              <div className="h5-order-card-header">
                <span className="h5-order-number">{order.order_number}</span>
                <span className={`h5-order-status h5-order-status-${order.status}`}>
                  {getStatusLabel(order.status)}
                </span>
              </div>
              <div className="h5-order-card-body">
                <span>共 {order.items_count} 件商品</span>
                <span>合计 ¥{Number(order.final_amount || order.total_amount).toFixed(2)}</span>
              </div>
              <div className="h5-order-card-footer">
                <span className="h5-order-time">{new Date(order.created_at).toLocaleString('zh-CN')}</span>
                <div className="h5-order-actions" onClick={(e) => e.stopPropagation()}>
                  {order.status === 'pending' && (
                    <Button size="mini" fill="outline" onClick={() => handleCancel(order.id)}>取消订单</Button>
                  )}
                  {order.status === 'shipped' && (
                    <Button size="mini" color="primary" onClick={() => handleConfirm(order.id)}>确认收货</Button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
