import React, { useState } from 'react';
import { Card, Select, DatePicker, Space, Button, Row, Col } from 'antd';
import { escapeHtml, validateInput } from '../../../utils/securityUtils';

const { RangePicker } = DatePicker;
const { Option } = Select;

interface FilterPanelProps {
  onTimeRangeChange: (value: string) => void;
  onDimensionChange: (values: string[]) => void;
  onDateRangeChange: (dates: [string, string] | null) => void;
  timeRange: string;
  dimensions: string[];
  dateRange?: [string, string] | null;
  availableDimensions?: string[];
  availableTimeRanges?: { value: string; label: string }[];
}

export const FilterPanel: React.FC<FilterPanelProps> = ({
  onTimeRangeChange,
  onDimensionChange,
  onDateRangeChange,
  timeRange,
  dimensions,
  dateRange,
  availableDimensions = ['department', 'team', 'role', 'status'],
  availableTimeRanges = [
    { value: '24h', label: '最近24小时' },
    { value: '7d', label: '最近7天' },
    { value: '30d', label: '最近30天' },
    { value: '90d', label: '最近90天' },
    { value: 'custom', label: '自定义日期' }
  ]
}) => {
  const [customDateRange, setCustomDateRange] = useState<[string, string] | null>(dateRange || null);

  // Validate and sanitize inputs
  const safeTimeRange = validateInput(timeRange, { maxLength: 20 }).sanitized;
  const safeDimensions = dimensions.map(dim => validateInput(dim, { maxLength: 50 }).sanitized);
  
  const handleTimeRangeChange = (value: string) => {
    const validated = validateInput(value, { maxLength: 20 });
    if (validated.isValid) {
      onTimeRangeChange(validated.sanitized);
    }
  };

  const handleDimensionChange = (values: string[]) => {
    const validatedValues = values.map(val => 
      validateInput(val, { maxLength: 50 }).sanitized
    );
    onDimensionChange(validatedValues);
  };

  const handleDateRangeChange = (dates: any) => {
    if (dates && dates.length === 2) {
      const startDate = validateInput(dates[0].format('YYYY-MM-DD'), { maxLength: 10 }).sanitized;
      const endDate = validateInput(dates[1].format('YYYY-MM-DD'), { maxLength: 10 }).sanitized;
      const range = [startDate, endDate] as [string, string];
      setCustomDateRange(range);
      onDateRangeChange(range);
    } else {
      setCustomDateRange(null);
      onDateRangeChange(null);
    }
  };

  return (
    <Card title="数据筛选" bordered={false}>
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} md={8}>
          <Space direction="vertical" style={{ width: '100%' }}>
            <label>时间范围</label>
            <Select
              value={safeTimeRange}
              onChange={handleTimeRangeChange}
              style={{ width: '100%' }}
            >
              {availableTimeRanges.map(range => (
                <Option key={range.value} value={range.value}>
                  {escapeHtml(range.label)}
                </Option>
              ))}
            </Select>
          </Space>
        </Col>
        
        <Col xs={24} sm={12} md={8}>
          <Space direction="vertical" style={{ width: '100%' }}>
            <label>维度</label>
            <Select
              mode="multiple"
              value={safeDimensions}
              onChange={handleDimensionChange}
              style={{ width: '100%' }}
              placeholder="选择维度"
            >
              {availableDimensions.map(dim => (
                <Option key={dim} value={dim}>
                  {escapeHtml(dim)}
                </Option>
              ))}
            </Select>
          </Space>
        </Col>
        
        {timeRange === 'custom' && (
          <Col xs={24} sm={24} md={8}>
            <Space direction="vertical" style={{ width: '100%' }}>
              <label>自定义日期</label>
              <RangePicker
                onChange={handleDateRangeChange}
                style={{ width: '100%' }}
              />
            </Space>
          </Col>
        )}
        
        <Col xs={24} sm={24} md={24}>
          <Space>
            <Button type="primary">应用筛选</Button>
            <Button>重置</Button>
          </Space>
        </Col>
      </Row>
    </Card>
  );
};