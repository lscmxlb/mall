import React, { useState, ReactNode } from 'react';
import { Layout, Row, Col, Card, Select, Button, Space } from 'antd';
import { escapeHtml } from '../../../utils/securityUtils';
import { SecurityEnhancedCard, SecurityEnhancedTitle } from '../../../utils/securityEnhancedComponents';
import { FilterPanel } from '../filter-panel/FilterPanel';
import { MetricCard } from '../metric-card/MetricCard';
import { ChartComponent } from '../chart/ChartComponent';

const { Content } = Layout;
const { Option } = Select;

interface DashboardItem {
  id: string;
  type: 'chart' | 'metric' | 'custom';
  title: string;
  component: ReactNode;
  size: 'small' | 'medium' | 'large';
  position: { x: number; y: number };
}

interface DashboardProps {
  title: string;
  description?: string;
  items: DashboardItem[];
  showFilters?: boolean;
}

export const Dashboard: React.FC<DashboardProps> = ({ 
  title, 
  description, 
  items, 
  showFilters = true 
}) => {
  const [layout, setLayout] = useState<'grid' | 'flexible'>('grid');
  const [timeRange, setTimeRange] = useState<string>('7d');
  const [dimensions, setDimensions] = useState<string[]>([]);

  // Validate and sanitize inputs
  const validatedTitle = escapeHtml(title);
  const validatedDescription = description ? escapeHtml(description) : '';

  const handleTimeRangeChange = (value: string) => {
    // Validate time range input
    const validTimeRanges = ['1d', '7d', '30d', '90d', '1y'];
    if (validTimeRanges.includes(value)) {
      setTimeRange(value);
    }
  };

  const handleDimensionChange = (values: string[]) => {
    // Validate dimension values
    const sanitizedValues = values.map(val => escapeHtml(val));
    setDimensions(sanitizedValues);
  };

  const renderDashboardItems = () => {
    return items.map((item) => {
      const sanitizedTitle = escapeHtml(item.title);
      return (
        <Col 
          key={item.id} 
          xs={24} 
          sm={12} 
          md={layout === 'grid' ? 12 : item.size === 'small' ? 8 : item.size === 'medium' ? 12 : 24}
          lg={layout === 'grid' ? 8 : item.size === 'small' ? 6 : item.size === 'medium' ? 8 : 12}
          xl={layout === 'grid' ? 6 : item.size === 'small' ? 4 : item.size === 'medium' ? 6 : 12}
        >
          <SecurityEnhancedCard 
            title={sanitizedTitle} 
            bordered={true} 
            style={{ height: '100%', minHeight: '200px' }}
          >
            {item.component}
          </SecurityEnhancedCard>
        </Col>
      );
    });
  };

  return (
    <Layout style={{ padding: '24px', background: '#fff' }}>
      <Content>
        <div style={{ marginBottom: '24px' }}>
          <SecurityEnhancedTitle level={1}>{validatedTitle}</SecurityEnhancedTitle>
          {validatedDescription && <p style={{ color: '#666' }}>{validatedDescription}</p>}
        </div>

        {showFilters && (
          <FilterPanel 
            onTimeRangeChange={handleTimeRangeChange}
            onDimensionChange={handleDimensionChange}
            timeRange={timeRange}
            dimensions={dimensions}
          />
        )}

        <Row gutter={[16, 16]} style={{ marginTop: '16px' }}>
          {renderDashboardItems()}
        </Row>
      </Content>
    </Layout>
  );
};