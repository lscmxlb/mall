import React from 'react';
import { Empty } from 'antd-mobile';

interface EmptyStateProps {
  description?: string;
  imageStyle?: React.CSSProperties;
  action?: React.ReactNode;
}

export default function EmptyState({ description = '暂无数据', action }: EmptyStateProps) {
  return (
    <div className="h5-empty-state">
      <Empty description={description} imageStyle={{ width: 128 }} />
      {action && <div className="h5-empty-state-action">{action}</div>}
    </div>
  );
}
