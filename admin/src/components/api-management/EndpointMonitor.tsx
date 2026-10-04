import React, { useState, useEffect, useCallback } from 'react';
import { Card, Table, Tag, Badge, Space, Button, Modal, Form, Input, Select, Switch, Typography, Row, Col, Statistic, Divider, Alert } from 'antd';
import { 
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, Cell
} from 'recharts';
import { 
  ApiOutlined, 
  PlayCircleOutlined, 
  PauseCircleOutlined, 
  SettingOutlined, 
  WarningOutlined, 
  CheckCircleOutlined,
  SyncOutlined,
  SearchOutlined,
  FilterOutlined
} from '@ant-design/icons';
import { useApiMonitoring } from '../../hooks/useApiMonitoring';
import type { Endpoint, EndpointStatus, MonitorConfig } from '../../types/api';

const { Title, Text } = Typography;
const { Option } = Select;

interface EndpointMonitorProps {
  endpoints?: Endpoint[];
  onEndpointUpdate?: (endpoint: Endpoint) => void;
  onAlertConfigChange?: (config: any) => void;
}

const EndpointMonitor: React.FC<EndpointMonitorProps> = ({ 
  endpoints = [], 
  onEndpointUpdate,
  onAlertConfigChange 
}) => {
  const [selectedEndpoint, setSelectedEndpoint] = useState<Endpoint | null>(null);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [monitorConfig, setMonitorConfig] = useState<MonitorConfig>({
    interval: 60, // seconds
    timeout: 10, // seconds
    alertThreshold: 500, // ms
    errorRateThreshold: 0.05, // 5%
    enabled: true
  });
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState<string>('all');
  const [loading, setLoading] = useState(false);

  const { 
    endpointStatuses, 
    performanceData, 
    errorRates,
    startMonitoring,
    stopMonitoring,
    refreshStatus,
    updateMonitorConfig
  } = useApiMonitoring();

  // Initialize monitoring when component mounts
  useEffect(() => {
    if (endpoints.length > 0) {
      startMonitoring(endpoints, monitorConfig);
    }
    
    return () => {
      stopMonitoring();
    };
  }, [endpoints, monitorConfig, startMonitoring, stopMonitoring]);

  const handleEditEndpoint = (endpoint: Endpoint) => {
    setSelectedEndpoint(endpoint);
    setIsModalVisible(true);
  };

  const handleModalOk = async (values: any) => {
    if (selectedEndpoint) {
      const updatedEndpoint = { ...selectedEndpoint, ...values };
      if (onEndpointUpdate) {
        onEndpointUpdate(updatedEndpoint);
      }
      setIsModalVisible(false);
      setSelectedEndpoint(null);
    }
  };

  const handleModalCancel = () => {
    setIsModalVisible(false);
    setSelectedEndpoint(null);
  };

  const handleConfigChange = (changedValues: any) => {
    const newConfig = { ...monitorConfig, ...changedValues };
    setMonitorConfig(newConfig);
    updateMonitorConfig(newConfig);
    if (onAlertConfigChange) {
      onAlertConfigChange(newConfig);
    }
  };

  const handleRefresh = async () => {
    setLoading(true);
    await refreshStatus();
    setLoading(false);
  };

  const getStatusColor = (status: string): string => {
    switch (status.toLowerCase()) {
      case 'healthy':
        return 'green';
      case 'warning':
        return 'orange';
      case 'critical':
        return 'red';
      case 'unknown':
        return 'gray';
      default:
        return 'blue';
    }
  };

  const getFilteredEndpoints = () => {
    let filtered = endpoints;
    
    if (searchTerm) {
      filtered = filtered.filter(endpoint => 
        endpoint.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        endpoint.url.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }
    
    if (filterStatus !== 'all') {
      filtered = filtered.filter(endpoint => {
        const status = endpointStatuses[endpoint.id]?.status || 'unknown';
        return status === filterStatus;
      });
    }
    
    return filtered;
  };

  const columns = [
    {
      title: 'Endpoint',
      dataIndex: 'name',
      key: 'name',
      render: (text: string, record: Endpoint) => (
        <Space>
          <ApiOutlined />
          <Text strong>{text}</Text>
          <Text type="secondary">{record.method}</Text>
        </Space>
      )
    },
    {
      title: 'URL',
      dataIndex: 'url',
      key: 'url',
      render: (text: string) => (
        <Text copyable>{text}</Text>
      )
    },
    {
      title: 'Status',
      key: 'status',
      render: (_: any, record: Endpoint) => {
        const statusInfo = endpointStatuses[record.id];
        const status = statusInfo?.status || 'unknown';
        const latency = statusInfo?.latency || 0;
        
        return (
          <Space>
            <Badge 
              color={getStatusColor(status)} 
              text={status.charAt(0).toUpperCase() + status.slice(1)}
            />
            {latency > 0 && (
              <Text type={latency > monitorConfig.alertThreshold ? 'danger' : 'secondary'}>
                {latency}ms
              </Text>
            )}
          </Space>
        );
      }
    },
    {
      title: 'Performance',
      key: 'performance',
      render: (_: any, record: Endpoint) => {
        const perfData = performanceData[record.id] || [];
        const latestLatency = perfData.length > 0 ? perfData[perfData.length - 1]?.latency : 0;
        
        return (
          <Space direction="vertical" size={0}>
            <Text>Latency: {latestLatency || 0}ms</Text>
            {perfData.length > 0 && (
              <ResponsiveContainer width={120} height={40}>
                <LineChart data={perfData.slice(-10)}>
                  <Line 
                    type="monotone" 
                    dataKey="latency" 
                    stroke="#8884d8" 
                    strokeWidth={1}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            )}
          </Space>
        );
      }
    },
    {
      title: 'Error Rate',
      key: 'errorRate',
      render: (_: any, record: Endpoint) => {
        const errorRate = errorRates[record.id] || 0;
        const isHighError = errorRate > monitorConfig.errorRateThreshold;
        
        return (
          <Tag color={isHighError ? 'red' : 'green'}>
            {(errorRate * 100).toFixed(2)}%
          </Tag>
        );
      }
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_: any, record: Endpoint) => (
        <Space>
          <Button 
            type="link" 
            icon={<SettingOutlined />} 
            onClick={() => handleEditEndpoint(record)}
          >
            Configure
          </Button>
          <Button 
            type="link" 
            icon={endpointStatuses[record.id]?.monitoring ? <PauseCircleOutlined /> : <PlayCircleOutlined />}
            onClick={() => {
              if (endpointStatuses[record.id]?.monitoring) {
                stopMonitoring([record]);
              } else {
                startMonitoring([record], monitorConfig);
              }
            }}
          >
            {endpointStatuses[record.id]?.monitoring ? 'Pause' : 'Monitor'}
          </Button>
        </Space>
      )
    }
  ];

  const filteredEndpoints = getFilteredEndpoints();

  return (
    <Card 
      title={
        <Space>
          <ApiOutlined />
          <Title level={4} style={{ margin: 0 }}>API Endpoint Monitor</Title>
        </Space>
      }
      extra={
        <Space>
          <Input
            placeholder="Search endpoints..."
            prefix={<SearchOutlined />}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            style={{ width: 200 }}
          />
          <Select
            placeholder="Filter by status"
            value={filterStatus}
            onChange={setFilterStatus}
            style={{ width: 150 }}
            allowClear
          >
            <Option value="all">All Statuses</Option>
            <Option value="healthy">Healthy</Option>
            <Option value="warning">Warning</Option>
            <Option value="critical">Critical</Option>
            <Option value="unknown">Unknown</Option>
          </Select>
          <Button 
            type="primary" 
            icon={<SyncOutlined spin={loading} />} 
            onClick={handleRefresh}
          >
            Refresh
          </Button>
        </Space>
      }
    >
      {monitorConfig.enabled && (
        <Alert
          message="Monitoring is active"
          description={`Checking endpoints every ${monitorConfig.interval} seconds`}
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
        />
      )}

      {/* Summary Statistics */}
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <Statistic 
            title="Total Endpoints" 
            value={endpoints.length} 
            prefix={<ApiOutlined />}
          />
        </Col>
        <Col span={6}>
          <Statistic 
            title="Healthy" 
            value={endpoints.filter(ep => endpointStatuses[ep.id]?.status === 'healthy').length}
            prefix={<CheckCircleOutlined style={{ color: '#52c41a' }} />}
          />
        </Col>
        <Col span={6}>
          <Statistic 
            title="Issues" 
            value={endpoints.filter(ep => 
              endpointStatuses[ep.id]?.status === 'warning' || 
              endpointStatuses[ep.id]?.status === 'critical'
            ).length}
            prefix={<WarningOutlined style={{ color: '#faad14' }} />}
          />
        </Col>
        <Col span={6}>
          <Statistic 
            title="Avg Latency" 
            value={endpoints.length > 0 ? 
              Math.round(endpoints.reduce((sum, ep) => 
                sum + (endpointStatuses[ep.id]?.latency || 0), 0) / endpoints.length
              ) : 0}
            suffix="ms"
          />
        </Col>
      </Row>

      {/* Performance Chart */}
      {Object.keys(performanceData).length > 0 && (
        <Card title="Performance Trends (Last 24 Hours)" style={{ marginBottom: 24 }}>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="timestamp" />
              <YAxis label={{ value: 'Latency (ms)', angle: -90, position: 'insideLeft' }} />
              <Tooltip />
              <Legend />
              {endpoints.map(endpoint => {
                const data = performanceData[endpoint.id] || [];
                return (
                  <Line 
                    key={endpoint.id}
                    type="monotone" 
                    dataKey="latency" 
                    name={endpoint.name}
                    data={data}
                    stroke={getStatusColor(endpointStatuses[endpoint.id]?.status || 'unknown')}
                    strokeWidth={2}
                  />
                );
              })}
            </LineChart>
          </ResponsiveContainer>
        </Card>
      )}

      {/* Error Rate Chart */}
      {Object.keys(errorRates).length > 0 && (
        <Card title="Error Rates" style={{ marginBottom: 24 }}>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={endpoints.map(ep => ({
              name: ep.name,
              errorRate: (errorRates[ep.id] || 0) * 100,
              status: endpointStatuses[ep.id]?.status || 'unknown'
            }))}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis label={{ value: 'Error Rate (%)', angle: -90, position: 'insideLeft' }} />
              <Tooltip formatter={(value) => [`${value}%`, 'Error Rate']} />
              <Bar dataKey="errorRate">
                {endpoints.map((entry, index) => (
                  <Cell 
                    key={`cell-${index}`} 
                    fill={getStatusColor(endpointStatuses[entry.id]?.status || 'unknown')} 
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
      )}

      {/* Endpoint Table */}
      <Table
        columns={columns}
        dataSource={filteredEndpoints}
        rowKey="id"
        pagination={{ pageSize: 10 }}
        loading={loading}
      />

      {/* Configuration Modal */}
      <Modal
        title="Monitoring Configuration"
        visible={isModalVisible}
        onCancel={handleModalCancel}
        footer={null}
        width={600}
      >
        <Form
          layout="vertical"
          initialValues={monitorConfig}
          onValuesChange={(_, allValues) => handleConfigChange(allValues)}
        >
          <Form.Item
            name="enabled"
            valuePropName="checked"
            label="Enable Monitoring"
          >
            <Switch />
          </Form.Item>
          
          <Divider />
          
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="interval"
                label="Check Interval (seconds)"
              >
                <Input type="number" min={10} max={3600} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="timeout"
                label="Request Timeout (seconds)"
              >
                <Input type="number" min={1} max={60} />
              </Form.Item>
            </Col>
          </Row>
          
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="alertThreshold"
                label="Latency Alert Threshold (ms)"
              >
                <Input type="number" min={100} max={10000} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="errorRateThreshold"
                label="Error Rate Alert Threshold (%)"
              >
                <Input type="number" min={0.1} max={100} step={0.1} />
              </Form.Item>
            </Col>
          </Row>
        </Form>
      </Modal>
    </Card>
  );
};

export default EndpointMonitor;