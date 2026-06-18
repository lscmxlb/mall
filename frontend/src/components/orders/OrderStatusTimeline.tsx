import React from 'react';
import { Timeline, Tag } from 'antd';

interface StatusHistoryItem {
  from_status: string;
  to_status: string;
  operator: string;
  reason?: string;
  created_at: string;
}

interface OrderStatusTimelineProps {
  history: StatusHistoryItem[];
}

const statusColors: Record<string, string> = {
  pending: 'gray',
  confirmed: 'blue',
  paid: 'green',
  shipped: 'orange',
  delivered: 'purple',
  completed: 'green',
  cancelled: 'red',
  refunded: 'orange',
};

const OrderStatusTimeline: React.FC<OrderStatusTimelineProps> = ({ history }) => {
  if (!history || history.length === 0) {
    return <p style={{ color: '#999' }}>暂无状态变更记录</p>;
  }

  return (
    <Timeline
      items={history.map((h) => ({
        color: statusColors[h.to_status] || 'gray',
        children: (
          <div>
            <div style={{ fontWeight: 500 }}>
              <Tag color={statusColors[h.from_status] || 'default'}>{h.from_status}</Tag>
              {' → '}
              <Tag color={statusColors[h.to_status] || 'default'}>{h.to_status}</Tag>
            </div>
            <div style={{ color: '#999', fontSize: 12, marginTop: 4 }}>
              操作人: {h.operator} | {h.created_at}
            </div>
            {h.reason && <div style={{ marginTop: 4, color: '#666' }}>备注: {h.reason}</div>}
          </div>
        ),
      }))}
    />
  );
};

export default OrderStatusTimeline;
