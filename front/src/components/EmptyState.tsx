import React from 'react';
import { Empty } from 'antd-mobile';

interface EmptyStateProps {
  description?: string;
  image?: React.ReactNode;
  imageStyle?: React.CSSProperties;
  action?: React.ReactNode;
}

export default function EmptyState({ description = '暂无数据', image, action }: EmptyStateProps) {
  return (
    <div className="h5-empty-state">
      {image && <div style={{ marginBottom: 12 }}>{image}</div>}
      <Empty description={description} imageStyle={{ width: 128 }} />
      {action && <div className="h5-empty-state-action">{action}</div>}
    </div>
  );
}
