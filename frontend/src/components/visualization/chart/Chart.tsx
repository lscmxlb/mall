import React, { useState, useEffect } from 'react';
import ReactECharts from 'echarts-for-react';
import type { EChartsOption } from 'echarts';
import { Card, Spin, Select, Button, Space, message } from 'antd';
import { DownloadOutlined } from '@ant-design/icons';
import { escapeHtml, validateInput, sanitizeCsvData } from '../../../utils/securityUtils';
import { SecurityEnhancedCard, SecurityEnhancedTitle } from '../../../utils/securityEnhancedComponents';

interface ChartProps {
  type: 'line' | 'bar' | 'pie' | 'scatter';
  data: any[];
  title?: string;
  height?: number;
  width?: string;
  onDrillDown?: (dataPoint: any) => void;
  loading?: boolean;
  exportable?: boolean;
}

const Chart: React.FC<ChartProps> = ({
  type,
  data,
  title = '',
  height = 300,
  width = '100%',
  onDrillDown,
  loading = false,
  exportable = true
}) => {
  const [chartOptions, setChartOptions] = useState<EChartsOption>({});
  const [currentType, setCurrentType] = useState(type);

  // Validate and sanitize inputs
  const validatedTitle = escapeHtml(title);
  const validatedData = data.map(item => ({
    ...item,
    name: item.name ? escapeHtml(String(item.name)) : item.x,
    value: item.value,
    x: item.x,
    y: item.y
  }));

  useEffect(() => {
    generateChartOptions(currentType, validatedData);
  }, [currentType, validatedData]);

  const generateChartOptions = (chartType: string, chartData: any[]) => {
    let options: EChartsOption = {
      title: {
        text: validatedTitle,
        left: 'center'
      },
      tooltip: {
        trigger: 'axis'
      },
      toolbox: {
        show: exportable,
        feature: {
          saveAsImage: { show: exportable }
        }
      }
    };

    switch (chartType) {
      case 'line':
        options = {
          ...options,
          xAxis: {
            type: 'category',
            data: chartData.map(item => item.name || item.x)
          },
          yAxis: {
            type: 'value'
          },
          series: [{
            type: 'line',
            data: chartData.map(item => item.value || item.y),
            smooth: true
          }]
        };
        break;
      
      case 'bar':
        options = {
          ...options,
          xAxis: {
            type: 'category',
            data: chartData.map(item => item.name || item.x)
          },
          yAxis: {
            type: 'value'
          },
          series: [{
            type: 'bar',
            data: chartData.map(item => item.value || item.y)
          }]
        };
        break;
      
      case 'pie':
        options = {
          ...options,
          tooltip: {
            trigger: 'item'
          },
          series: [{
            type: 'pie',
            radius: '50%',
            data: chartData.map(item => ({
              name: item.name,
              value: item.value
            }))
          }]
        };
        break;
      
      case 'scatter':
        options = {
          ...options,
          xAxis: {
            type: 'value'
          },
          yAxis: {
            type: 'value'
          },
          series: [{
            type: 'scatter',
            data: chartData.map(item => [item.x, item.y])
          }]
        };
        break;
    }

    setChartOptions(options);
  };

  const handleExportCSV = () => {
    // Sanitize CSV data to prevent CSV injection
    const sanitizedData = sanitizeCsvData([
      ['Name', 'Value'],
      ...validatedData.map(item => [item.name || item.x, item.value || item.y])
    ]);
    
    const csvContent = sanitizedData.map(row => row.join(',')).join('\n');
    
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.setAttribute('href', url);
    link.setAttribute('download', `${validatedTitle || 'chart'}.csv`);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const handleTypeChange = (value: string) => {
    // Validate chart type
    const validTypes = ['line', 'bar', 'pie', 'scatter'];
    if (validTypes.includes(value)) {
      setCurrentType(value as any);
    }
  };

  return (
    <SecurityEnhancedCard 
      style={{ width, height: height + 60 }}
      bodyStyle={{ padding: 0, height: '100%' }}
      title={validatedTitle}
      extra={
        <Space>
          {exportable && (
            <Button icon={<DownloadOutlined />} size="small" onClick={handleExportCSV}>
              CSV
            </Button>
          )}
          <Select
            size="small"
            value={currentType}
            onChange={handleTypeChange}
            options={[
              { value: 'line', label: '折线图' },
              { value: 'bar', label: '柱状图' },
              { value: 'pie', label: '饼图' },
              { value: 'scatter', label: '散点图' }
            ]}
          />
        </Space>
      }
    >
      <Spin spinning={loading}>
        <div style={{ height: height - 40, width: '100%' }}>
          <ReactECharts
            option={chartOptions}
            style={{ height: '100%', width: '100%' }}
            onEvents={{
              click: (params: any) => {
                if (onDrillDown) {
                  onDrillDown(params);
                }
              }
            }}
          />
        </div>
      </Spin>
    </SecurityEnhancedCard>
  );
};

export default Chart;