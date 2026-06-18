import React, { useState } from 'react';
import { Button, Space, message, Checkbox, Modal } from 'antd';
import { CheckCircleOutlined, TruckOutlined, CloseCircleOutlined, RedoOutlined } from '@ant-design/icons';
import { orderApi } from '../../services/api';

interface BatchOperationProps {
  selectedOrders: number[];
  onBatchCompleted: () => void;
}

const OrderBatchOperations: React.FC<BatchOperationProps> = ({ selectedOrders, onBatchCompleted }) => {
  const [visible, setVisible] = useState(false);
  const [operation, setOperation] = useState<'updateStatus' | 'ship' | 'refund' | 'cancel'>('updateStatus');
  const [status, setStatus] = useState('confirmed');
  const [trackingNumber, setTrackingNumber] = useState('');
  const [loading, setLoading] = useState(false);

  const handleBatchOperation = async () => {
    setLoading(true);
    try {
      const promises = selectedOrders.map(async (orderId) => {
        switch (operation) {
          case 'updateStatus':
            return orderApi.update(orderId, { status });
          case 'ship':
            return orderApi.update(orderId, { 
              status: 'shipped',
              tracking_number: trackingNumber
            });
          case 'refund':
            return orderApi.update(orderId, { status: 'refunded' });
          case 'cancel':
            return orderApi.update(orderId, { status: 'cancelled' });
          default:
            return Promise.resolve();
        }
      });

      await Promise.all(promises);
      message.success(`批量操作成功，处理了 ${selectedOrders.length} 个订单`);
      setVisible(false);
      onBatchCompleted();
    } catch (error) {
      console.error('批量操作失败:', error);
      message.error('批量操作失败');
    } finally {
      setLoading(false);
    }
  };

  const showBatchModal = () => {
    setVisible(true);
  };

  const handleCancel = () => {
    setVisible(false);
    setOperation('updateStatus');
    setStatus('confirmed');
    setTrackingNumber('');
  };

  return (
    <>
      <Button type="primary" onClick={showBatchModal}>
        批量操作 ({selectedOrders.length})
      </Button>

      <Modal
        title="批量订单操作"
        open={visible}
        onOk={handleBatchOperation}
        onCancel={handleCancel}
        confirmLoading={loading}
        okText="执行批量操作"
        cancelText="取消"
      >
        <div style={{ marginBottom: 16 }}>
          <strong>选中订单:</strong> {selectedOrders.length} 个
        </div>

        <div style={{ marginBottom: 16 }}>
          <strong>操作类型:</strong>
          <Space direction="vertical" style={{ display: 'block', marginTop: 8 }}>
            <Checkbox 
              checked={operation === 'updateStatus'} 
              onChange={(e) => e.target.checked && setOperation('updateStatus')}
            >
              更新状态
            </Checkbox>
            <Checkbox 
              checked={operation === 'ship'} 
              onChange={(e) => e.target.checked && setOperation('ship')}
            >
              发货
            </Checkbox>
            <Checkbox 
              checked={operation === 'refund'} 
              onChange={(e) => e.target.checked && setOperation('refund')}
            >
              退款
            </Checkbox>
            <Checkbox 
              checked={operation === 'cancel'} 
              onChange={(e) => e.target.checked && setOperation('cancel')}
            >
              取消订单
            </Checkbox>
          </Space>
        </div>

        {operation === 'updateStatus' && (
          <div style={{ marginBottom: 16 }}>
            <strong>目标状态:</strong>
            <Space style={{ display: 'block', marginTop: 8 }}>
              <Button 
                icon={<CheckCircleOutlined />}
                onClick={() => setStatus('confirmed')}
                type={status === 'confirmed' ? 'primary' : 'default'}
              >
                已确认
              </Button>
              <Button 
                icon={<TruckOutlined />}
                onClick={() => setStatus('shipped')}
                type={status === 'shipped' ? 'primary' : 'default'}
              >
                已发货
              </Button>
              <Button 
                icon={<CheckCircleOutlined />}
                onClick={() => setStatus('delivered')}
                type={status === 'delivered' ? 'primary' : 'default'}
              >
                已送达
              </Button>
              <Button 
                icon={<CloseCircleOutlined />}
                onClick={() => setStatus('cancelled')}
                type={status === 'cancelled' ? 'primary' : 'default'}
              >
                已取消
              </Button>
              <Button 
                icon={<RedoOutlined />}
                onClick={() => setStatus('refunded')}
                type={status === 'refunded' ? 'primary' : 'default'}
              >
                已退款
              </Button>
            </Space>
          </div>
        )}

        {operation === 'ship' && (
          <div style={{ marginBottom: 16 }}>
            <strong>物流信息:</strong>
            <div style={{ marginTop: 8 }}>
              <input
                type="text"
                value={trackingNumber}
                onChange={(e) => setTrackingNumber(e.target.value)}
                placeholder="请输入物流单号"
                style={{ width: '100%', padding: '8px', border: '1px solid #d9d9d9', borderRadius: 4 }}
              />
            </div>
          </div>
        )}

        <div style={{ color: '#999', fontSize: '12px' }}>
          注意：批量操作将对所有选中的订单执行相同的操作，请谨慎操作。
        </div>
      </Modal>
    </>
  );
};

export default OrderBatchOperations;