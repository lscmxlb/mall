import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Progress, Table, Alert, Button, Modal, Form, Input, Select, Switch, Space } from 'antd';
import { 
  HeartOutlined, 
  CloudServerOutlined, 
  DatabaseOutlined, 
  ApiOutlined, 
  WarningOutlined, 
  CheckCircleOutlined,
  SyncOutlined,
  SettingOutlined,
  BellOutlined,
  NotificationOutlined
} from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import { healthService, notificationService } from '../../services/api';

interface HealthMetric {
  id: string;
  name: string;
  status: 'healthy' | 'warning' | 'critical';
  value: number;
  unit: string;
  threshold: { warning: number; critical: number };
}

interface SystemComponent {
  id: string;
  name: string;
  type: 'database' | 'api' | 'cache' | 'storage' | 'queue';
  status: 'operational' | 'degraded' | 'down';
  lastChecked: string;
  responseTime: number;
  uptime: string;
}

interface AlertRule {
  id: string;
  name: string;
  metric: string;
  condition: 'above' | 'below' | 'equals';
  threshold: number;
  severity: 'info' | 'warning' | 'error' | 'critical';
  channels: string[];
  enabled: boolean;
}

const { Option } = Select;

const SystemHealthPanel: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [metrics, setMetrics] = useState<HealthMetric[]>([]);
  const [components, setComponents] = useState<SystemComponent[]>([]);
  const [alertRules, setAlertRules] = useState<AlertRule[]>([]);
  const [showAlertModal, setShowAlertModal] = useState(false);
  const [selectedRule, setSelectedRule] = useState<AlertRule | null>(null);
  const [refreshInterval, setRefreshInterval] = useState(30); // seconds
  const [autoRefresh, setAutoRefresh] = useState(true);

  // Fetch system health data
  const fetchHealthData = async () => {
    try {
      setLoading(true);
      const [metricsData, componentsData, rulesData] = await Promise.all([
        healthService.getMetrics(),
        healthService.getComponents(),
        notificationService.getAlertRules()
      ]);
      
      setMetrics(metricsData);
      setComponents(componentsData);
      setAlertRules(rulesData);
    } catch (error) {
      console.error('Failed to fetch health data:', error);
    } finally {
      setLoading(false);
    }
  };

  // Auto-refresh effect
  useEffect(() => {
    fetchHealthData();
    
    let intervalId: NodeJS.Timeout;
    if (autoRefresh) {
      intervalId = setInterval(fetchHealthData, refreshInterval * 1000);
    }
    
    return () => {
      if (intervalId) {
        clearInterval(intervalId);
      }
    };
  }, [autoRefresh, refreshInterval]);

  // Handle alert rule creation/editing
  const handleSaveAlertRule = async (values: any) => {
    try {
      if (selectedRule) {
        // Update existing rule
        await notificationService.updateAlertRule(selectedRule.id, values);
      } else {
        // Create new rule
        await notificationService.createAlertRule(values);
      }
      await fetchHealthData();
      setShowAlertModal(false);
      setSelectedRule(null);
    } catch (error) {
      console.error('Failed to save alert rule:', error);
    }
  };

  // Handle alert rule deletion
  const handleDeleteAlertRule = async (id: string) => {
    try {
      await notificationService.deleteAlertRule(id);
      await fetchHealthData();
    } catch (error) {
      console.error('Failed to delete alert rule:', error);
    }
  };

  // Handle test notification
  const handleTestNotification = async (ruleId: string) => {
    try {
      await notificationService.testAlertRule(ruleId);
    } catch (error) {
      console.error('Failed to test notification:', error);
    }
  };

  // Metrics columns
  const metricsColumns: ColumnsType<HealthMetric> = [
    {
      title: 'Metric',
      dataIndex: 'name',
      key: 'name',
      render: (text, record) => (
        <Space>
          {record.name}
          {record.status === 'critical' && <WarningOutlined style={{ color: '#ff4d4f' }} />}
          {record.status === 'warning' && <WarningOutlined style={{ color: '#faad14' }} />}
          {record.status === 'healthy' && <CheckCircleOutlined style={{ color: '#52c41a' }} />}
        </Space>
      )
    },
    {
      title: 'Value',
      dataIndex: 'value',
      key: 'value',
      render: (value, record) => `${value} ${record.unit}`
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status) => {
        const statusMap: Record<string, { color: string; text: string }> = {
          healthy: { color: '#52c41a', text: 'Healthy' },
          warning: { color: '#faad14', text: 'Warning' },
          critical: { color: '#ff4d4f', text: 'Critical' }
        };
        const { color, text } = statusMap[status] || { color: '#d9d9d9', text: 'Unknown' };
        return <span style={{ color }}>{text}</span>;
      }
    },
    {
      title: 'Progress',
      key: 'progress',
      render: (_, record) => {
        const percentage = Math.min(100, (record.value / record.threshold.critical) * 100);
        const status = record.status === 'critical' ? 'exception' : 
                      record.status === 'warning' ? 'active' : 'normal';
        return <Progress percent={percentage} status={status as any} size="small" />;
      }
    }
  ];

  // Components columns
  const componentsColumns: ColumnsType<SystemComponent> = [
    {
      title: 'Component',
      dataIndex: 'name',
      key: 'name',
      render: (text, record) => (
        <Space>
          {record.type === 'database' && <DatabaseOutlined />}
          {record.type === 'api' && <ApiOutlined />}
          {record.type === 'cache' && <CloudServerOutlined />}
          {record.type === 'storage' && <CloudServerOutlined />}
          {record.type === 'queue' && <CloudServerOutlined />}
          {text}
        </Space>
      )
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status) => {
        const statusMap: Record<string, { color: string; text: string }> = {
          operational: { color: '#52c41a', text: 'Operational' },
          degraded: { color: '#faad14', text: 'Degraded' },
          down: { color: '#ff4d4f', text: 'Down' }
        };
        const { color, text } = statusMap[status] || { color: '#d9d9d9', text: 'Unknown' };
        return <span style={{ color }}>{text}</span>;
      }
    },
    {
      title: 'Response Time',
      dataIndex: 'responseTime',
      key: 'responseTime',
      render: (time) => `${time}ms`
    },
    {
      title: 'Uptime',
      dataIndex: 'uptime',
      key: 'uptime'
    },
    {
      title: 'Last Checked',
      dataIndex: 'lastChecked',
      key: 'lastChecked'
    }
  ];

  // Alert rules columns
  const alertRulesColumns: ColumnsType<AlertRule> = [
    {
      title: 'Rule Name',
      dataIndex: 'name',
      key: 'name'
    },
    {
      title: 'Metric',
      dataIndex: 'metric',
      key: 'metric'
    },
    {
      title: 'Condition',
      key: 'condition',
      render: (_, record) => `${record.condition} ${record.threshold}`
    },
    {
      title: 'Severity',
      dataIndex: 'severity',
      key: 'severity',
      render: (severity) => {
        const severityMap: Record<string, { color: string; text: string }> = {
          info: { color: '#1890ff', text: 'Info' },
          warning: { color: '#faad14', text: 'Warning' },
          error: { color: '#ff4d4f', text: 'Error' },
          critical: { color: '#722ed1', text: 'Critical' }
        };
        const { color, text } = severityMap[severity] || { color: '#d9d9d9', text: 'Unknown' };
        return <span style={{ color }}>{text}</span>;
      }
    },
    {
      title: 'Channels',
      dataIndex: 'channels',
      key: 'channels',
      render: (channels) => channels.join(', ')
    },
    {
      title: 'Enabled',
      dataIndex: 'enabled',
      key: 'enabled',
      render: (enabled) => enabled ? 'Yes' : 'No'
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_, record) => (
        <Space>
          <Button 
            type="link" 
            onClick={() => {
              setSelectedRule(record);
              setShowAlertModal(true);
            }}
          >
            Edit
          </Button>
          <Button 
            type="link" 
            danger
            onClick={() => handleDeleteAlertRule(record.id)}
          >
            Delete
          </Button>
          <Button 
            type="link"
            icon={<BellOutlined />}
            onClick={() => handleTestNotification(record.id)}
          >
            Test
          </Button>
        </Space>
      )
    }
  ];

  // Overall system status
  const getOverallStatus = () => {
    const criticalCount = components.filter(c => c.status === 'down').length;
    const warningCount = components.filter(c => c.status === 'degraded').length;
    
    if (criticalCount > 0) return { status: 'critical', color: '#ff4d4f', text: 'Critical' };
    if (warningCount > 0) return { status: 'warning', color: '#faad14', text: 'Warning' };
    return { status: 'healthy', color: '#52c41a', text: 'Healthy' };
  };

  const overallStatus = getOverallStatus();

  return (
    <div className="system-health-panel">
      <Card 
        title={
          <Space>
            <HeartOutlined />
            System Health Dashboard
          </Space>
        }
        extra={
          <Space>
            <Switch
              checked={autoRefresh}
              onChange={setAutoRefresh}
              checkedChildren="Auto"
              unCheckedChildren="Manual"
            />
            {autoRefresh && (
              <Select
                value={refreshInterval}
                onChange={setRefreshInterval}
                style={{ width: 120 }}
                size="small"
              >
                <Option value={10}>10s</Option>
                <Option value={30}>30s</Option>
                <Option value={60}>1m</Option>
                <Option value={300}>5m</Option>
              </Select>
            )}
            <Button 
              icon={<SyncOutlined spin={loading} />} 
              onClick={fetchHealthData}
              disabled={autoRefresh}
            >
              Refresh
            </Button>
            <Button 
              icon={<SettingOutlined />} 
              onClick={() => setShowAlertModal(true)}
            >
              Add Alert Rule
            </Button>
          </Space>
        }
      >
        {/* Overall Status */}
        <Alert
          message={`Overall System Status: ${overallStatus.text}`}
          type={overallStatus.status === 'critical' ? 'error' : 
                overallStatus.status === 'warning' ? 'warning' : 'success'}
          showIcon
          style={{ marginBottom: 16 }}
        />

        {/* Key Metrics */}
        <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
          {metrics.slice(0, 4).map(metric => (
            <Col xs={24} sm={12} md={6} key={metric.id}>
              <Card size="small">
                <Statistic
                  title={metric.name}
                  value={metric.value}
                  suffix={metric.unit}
                  valueStyle={{ 
                    color: metric.status === 'critical' ? '#ff4d4f' : 
                           metric.status === 'warning' ? '#faad14' : '#52c41a'
                  }}
                />
                <Progress 
                  percent={Math.min(100, (metric.value / metric.threshold.critical) * 100)} 
                  status={metric.status === 'critical' ? 'exception' : 
                         metric.status === 'warning' ? 'active' : 'normal'}
                  size="small"
                  style={{ marginTop: 8 }}
                />
              </Card>
            </Col>
          ))}
        </Row>

        {/* Detailed Metrics Table */}
        <Card title="Detailed Metrics" style={{ marginBottom: 24 }}>
          <Table
            columns={metricsColumns}
            dataSource={metrics}
            rowKey="id"
            loading={loading}
            pagination={{ pageSize: 5 }}
          />
        </Card>

        {/* System Components */}
        <Card title="System Components" style={{ marginBottom: 24 }}>
          <Table
            columns={componentsColumns}
            dataSource={components}
            rowKey="id"
            loading={loading}
            pagination={{ pageSize: 5 }}
          />
        </Card>

        {/* Alert Rules */}
        <Card title="Alert Rules">
          <Table
            columns={alertRulesColumns}
            dataSource={alertRules}
            rowKey="id"
            loading={loading}
            pagination={{ pageSize: 5 }}
          />
        </Card>
      </Card>

      {/* Alert Rule Modal */}
      <Modal
        title={selectedRule ? 'Edit Alert Rule' : 'Create Alert Rule'}
        open={showAlertModal}
        onCancel={() => {
          setShowAlertModal(false);
          setSelectedRule(null);
        }}
        footer={null}
        width={600}
      >
        <Form
          layout="vertical"
          onFinish={handleSaveAlertRule}
          initialValues={selectedRule || {}}
        >
          <Form.Item
            name="name"
            label="Rule Name"
            rules={[{ required: true, message: 'Please enter a rule name' }]}
          >
            <Input placeholder="Enter rule name" />
          </Form.Item>

          <Form.Item
            name="metric"
            label="Metric"
            rules={[{ required: true, message: 'Please select a metric' }]}
          >
            <Select placeholder="Select metric">
              {metrics.map(metric => (
                <Option key={metric.id} value={metric.id}>
                  {metric.name}
                </Option>
              ))}
            </Select>
          </Form.Item>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="condition"
                label="Condition"
                rules={[{ required: true, message: 'Please select a condition' }]}
              >
                <Select placeholder="Select condition">
                  <Option value="above">Above</Option>
                  <Option value="below">Below</Option>
                  <Option value="equals">Equals</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="threshold"
                label="Threshold"
                rules={[{ required: true, message: 'Please enter a threshold' }]}
              >
                <Input type="number" placeholder="Enter threshold" />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item
            name="severity"
            label="Severity"
            rules={[{ required: true, message: 'Please select severity' }]}
          >
            <Select placeholder="Select severity">
              <Option value="info">Info</Option>
              <Option value="warning">Warning</Option>
              <Option value="error">Error</Option>
              <Option value="critical">Critical</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="channels"
            label="Notification Channels"
            rules={[{ required: true, message: 'Please select at least one channel' }]}
          >
            <Select mode="multiple" placeholder="Select channels">
              <Option value="email">Email</Option>
              <Option value="slack">Slack</Option>
              <Option value="sms">SMS</Option>
              <Option value="webhook">Webhook</Option>
            </Select>
          </Form.Item>

          <Form.Item name="enabled" valuePropName="checked">
            <Switch checkedChildren="Enabled" unCheckedChildren="Disabled" />
          </Form.Item>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {selectedRule ? 'Update' : 'Create'}
              </Button>
              <Button 
                onClick={() => {
                  setShowAlertModal(false);
                  setSelectedRule(null);
                }}
              >
                Cancel
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SystemHealthPanel;