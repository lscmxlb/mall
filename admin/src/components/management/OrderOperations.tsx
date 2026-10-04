import React, { useState } from 'react';
import { Button, message, Select, Input, Tag } from 'antd';
import { TruckOutlined, RedoOutlined, CloseCircleOutlined, CheckCircleOutlined } from '@ant-design/icons';
import { useParams } from 'react-router-dom';
import { orderApi, ordersP2Api } from '../../services/api';

const { Option } = Select;

interface OrderOperationProps {
  order: any;
  onOrderUpdated: () => void;
}

// 状态机（与后端 orders.services.STATUS_TRANSITIONS 对齐）
const NEXT_STATUS: Record<string, { value: string; label: string }[]> = {
  pending: [
    { value: 'confirmed', label: '确认订单' },
    { value: 'cancelled', label: '取消订单' },
  ],
  confirmed: [
    { value: 'shipped', label: '发货' },
    { value: 'delivered', label: '直接完成' },
    { value: 'refunded', label: '退款' },
  ],
  shipped: [{ value: 'delivered', label: '确认送达' }],
  delivered: [{ value: 'refunded', label: '退款' }],
};

const OrderOperations: React.FC<OrderOperationProps> = ({ order, onOrderUpdated }) => {
  const params = useParams();
  const [loading, setLoading] = useState(false);
  const nextOptions = NEXT_STATUS[order?.status] || [];
  const [targetStatus, setTargetStatus] = useState<string>(nextOptions[0]?.value || '');
  const [trackingNumber, setTrackingNumber] = useState(order?.express_tracking_no || '');

  const orderId = Number(params.id);

  const refresh = () => onOrderUpdated();

  // 通用状态流转（走后端状态机）
  const handleTransition = async (newStatus: string, extra?: Record<string, any>) => {
    setLoading(true);
    try {
      await orderApi.transition(orderId, newStatus, extra?.reason);
      message.success(`订单已变更为 ${NEXT_STATUS[order.status]?.find((s) => s.value === newStatus)?.label || newStatus}`);
      refresh();
    } catch (error: any) {
      console.error('更新订单状态失败:', error);
      message.error(error.message || '更新订单状态失败');
    } finally {
      setLoading(false);
    }
  };

  // 发货：可选录入快递单号 + 状态流转为已发货
  const handleShipOrder = async () => {
    setLoading(true);
    try {
      if (trackingNumber) {
        try {
          await ordersP2Api.createExpress(orderId, { tracking_no: trackingNumber });
        } catch (err: any) {
          // 已录入过发货信息的订单不阻断发货
          if (!String(err?.message || '').includes('已有发货信息')) {
            message.warning(err?.message || '发货信息录入失败');
          }
        }
      }
      await orderApi.transition(orderId, 'shipped');
      message.success('订单已发货');
      refresh();
    } catch (error: any) {
      console.error('发货失败:', error);
      message.error(error.message || '发货失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCancelOrder = async () => {
    setLoading(true);
    try {
      await orderApi.cancel(orderId);
      message.success('订单已取消');
      refresh();
    } catch (error: any) {
      console.error('取消订单失败:', error);
      message.error(error.message || '取消订单失败');
    } finally {
      setLoading(false);
    }
  };

  const handleCompleteOrder = async () => {
    setLoading(true);
    try {
      await orderApi.complete(orderId);
      message.success('订单已送达');
      refresh();
    } catch (error: any) {
      console.error('完成订单失败:', error);
      message.error(error.message || '完成订单失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ marginBottom: 24 }}>
      <h3>订单操作</h3>
      <div style={{ marginBottom: 12 }}>
        当前状态：<Tag color="blue">{order?.status}</Tag>
        {nextOptions.length === 0 && <span style={{ color: '#999' }}>（终态，无可执行操作）</span>}
      </div>

      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'center' }}>
        {nextOptions.length > 0 && (
          <div>
            <span style={{ marginRight: 8 }}>流转到:</span>
            <Select
              value={targetStatus || nextOptions[0]?.value}
              onChange={(value) => setTargetStatus(value)}
              style={{ width: 150 }}
              disabled={loading}
            >
              {nextOptions.map((s) => (
                <Option key={s.value} value={s.value}>{s.label}</Option>
              ))}
            </Select>
            <Button
              type="primary"
              onClick={() => handleTransition(targetStatus || nextOptions[0]?.value)}
              loading={loading}
              style={{ marginLeft: 8 }}
            >
              执行流转
            </Button>
          </div>
        )}

        {/* 发货操作 */}
        {order?.status === 'confirmed' && (
          <>
            <div>
              <span style={{ marginRight: 8 }}>物流单号:</span>
              <Input
                value={trackingNumber}
                onChange={(e) => setTrackingNumber(e.target.value)}
                placeholder="选填，录入发货信息"
                style={{ width: 200 }}
              />
            </div>
            <Button
              icon={<TruckOutlined />}
              onClick={handleShipOrder}
              loading={loading}
            >
              发货
            </Button>
          </>
        )}

        {/* 送达 */}
        {order?.status === 'shipped' && (
          <Button
            icon={<CheckCircleOutlined />}
            type="primary"
            onClick={handleCompleteOrder}
            loading={loading}
          >
            确认送达
          </Button>
        )}

        {/* 退款 */}
        {(order?.status === 'confirmed' || order?.status === 'delivered') && (
          <Button
            icon={<RedoOutlined />}
            danger
            onClick={() => handleTransition('refunded')}
            loading={loading}
          >
            退款
          </Button>
        )}

        {/* 取消订单 */}
        {order?.status === 'pending' && (
          <Button
            icon={<CloseCircleOutlined />}
            danger
            onClick={handleCancelOrder}
            loading={loading}
          >
            取消订单
          </Button>
        )}
      </div>
    </div>
  );
};

export default OrderOperations;
