import React, { useState, useEffect } from 'react';
import { Button, Space, message, Select, Input, DatePicker } from 'antd';
import { CheckCircleOutlined, TruckOutlined, RedoOutlined, CloseCircleOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { orderApi } from '../../services/api';

const { Option } = Select;
const { RangePicker } = DatePicker;

interface OrderOperationProps {
  order: any;
  onOrderUpdated: () => void;
}

const OrderOperations: React.FC<OrderOperationProps> = ({ order, onOrderUpdated }) => {
  const navigate = useNavigate();
  const params = useParams();
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState(order?.status || 'pending');
  const [trackingNumber, setTrackingNumber] = useState('');
  const [shippingDate, setShippingDate] = useState<any>(null);

  // 更新订单状态
  const handleUpdateStatus = async (newStatus: string) => {
    setLoading(true);
    try {
      await orderApi.update(Number(params.id), { status: newStatus });
      message.success('订单状态更新成功');
      setStatus(newStatus);
      onOrderUpdated();
    } catch (error) {
      console.error('更新订单状态失败:', error);
      message.error('更新订单状态失败');
    } finally {
      setLoading(false);
    }
  };

  // 发货操作
  const handleShipOrder = async () => {
    if (!trackingNumber) {
      message.warning('请输入物流单号');
      return;
    }
    
    setLoading(true);
    try {
      await orderApi.update(Number(params.id), { 
        status: 'shipped',
        tracking_number: trackingNumber,
        shipping_date: shippingDate ? shippingDate.toISOString().split('T')[0] : undefined
      });
      message.success('订单已发货');
      setStatus('shipped');
      onOrderUpdated();
    } catch (error) {
      console.error('发货失败:', error);
      message.error('发货失败');
    } finally {
      setLoading(false);
    }
  };

  // 退款操作
  const handleRefundOrder = async () => {
    setLoading(true);
    try {
      await orderApi.update(Number(params.id), { status: 'refunded' });
      message.success('订单已退款');
      setStatus('refunded');
      onOrderUpdated();
    } catch (error) {
      console.error('退款失败:', error);
      message.error('退款失败');
    } finally {
      setLoading(false);
    }
  };

  // 取消订单
  const handleCancelOrder = async () => {
    setLoading(true);
    try {
      await orderApi.update(Number(params.id), { status: 'cancelled' });
      message.success('订单已取消');
      setStatus('cancelled');
      onOrderUpdated();
    } catch (error) {
      console.error('取消订单失败:', error);
      message.error('取消订单失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ marginBottom: 24 }}>
      <h3>订单操作</h3>
      
      <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'center' }}>
        {/* 状态变更 */}
        <div>
          <span style={{ marginRight: 8 }}>状态:</span>
          <Select
            value={status}
            onChange={(value) => setStatus(value)}
            style={{ width: 150 }}
            disabled={loading}
          >
            <Option value="pending">待处理</Option>
            <Option value="confirmed">已确认</Option>
            <Option value="shipped">已发货</Option>
            <Option value="delivered">已送达</Option>
            <Option value="cancelled">已取消</Option>
            <Option value="refunded">已退款</Option>
          </Select>
          <Button 
            type="primary" 
            onClick={() => handleUpdateStatus(status)}
            loading={loading}
            style={{ marginLeft: 8 }}
          >
            更新状态
          </Button>
        </div>

        {/* 发货操作 */}
        {status === 'confirmed' && (
          <>
            <div>
              <span style={{ marginRight: 8 }}>物流单号:</span>
              <Input
                value={trackingNumber}
                onChange={(e) => setTrackingNumber(e.target.value)}
                placeholder="请输入物流单号"
                style={{ width: 200 }}
              />
            </div>
            <div>
              <span style={{ marginRight: 8 }}>发货日期:</span>
              <DatePicker 
                value={shippingDate}
                onChange={(date) => setShippingDate(date)}
                style={{ width: 150 }}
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

        {/* 退款操作 */}
        {(status === 'delivered' || status === 'shipped') && (
          <Button 
            icon={<RedoOutlined />}
            danger
            onClick={handleRefundOrder}
            loading={loading}
          >
            退款
          </Button>
        )}

        {/* 取消订单 */}
        {status === 'pending' && (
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