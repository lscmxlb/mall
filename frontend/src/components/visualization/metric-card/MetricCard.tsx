import React from 'react';
import { Card, Statistic, Tooltip } from 'antd';
import { InfoCircleOutlined } from '@ant-design/icons';
import { escapeHtmlObject } from '../../../utils/securityUtils';

interface MetricCardProps {
  title: string;
  value: string | number;
  description?: string;
  trend?: 'up' | 'down' | 'neutral';
  trendValue?: number;
  unit?: string;
  loading?: boolean;
}

export const MetricCard: React.FC<MetricCardProps> = ({ 
  title, 
  value, 
  description, 
  trend, 
  trendValue, 
  unit = '',
  loading = false 
}) => {
  // 应用XSS防护
  const safeTitle = escapeHtmlObject(title);
  const safeDescription = escapeHtmlObject(description);
  const safeValue = escapeHtmlObject(value);
  const safeUnit = escapeHtmlObject(unit);

  const getTrendColor = () => {
    if (trend === 'up') return '#52c41a';
    if (trend === 'down') return '#ff4d4f';
    return '#8c8c8c';
  };

  const getTrendIcon = () => {
    if (trend === 'up') return '↑';
    if (trend === 'down') return '↓';
    return '→';
  };

  return (
    <Card 
      loading={loading}
      style={{ height: '100%' }}
    >
      <Statistic
        title={
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            {safeTitle}
            {description && (
              <Tooltip title={safeDescription}>
                <InfoCircleOutlined style={{ color: '#8c8c8c' }} />
              </Tooltip>
            )}
          </div>
        }
        value={safeValue}
        suffix={safeUnit}
        valueStyle={{ 
          color: '#333',
          fontSize: '24px',
          fontWeight: 'bold'
        }}
      />
      {trend && trendValue !== undefined && (
        <div style={{ 
          marginTop: '8px', 
          color: getTrendColor(),
          fontSize: '14px',
          display: 'flex',
          alignItems: 'center',
          gap: '4px'
        }}>
          {getTrendIcon()} {trendValue}%
        </div>
      )}
    </Card>
  );
};