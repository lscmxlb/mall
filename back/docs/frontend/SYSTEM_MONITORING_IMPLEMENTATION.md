# System Monitoring Implementation

## Overview

This document outlines the implementation details for the system monitoring features in Stage 8 of the frontend development. The system monitoring functionality provides real-time visibility into API performance, system health, and maintenance scheduling.

## Architecture

The system monitoring implementation follows a modular architecture with the following key components:

1. **SystemHealthPanel** - Displays overall system health metrics
2. **EndpointMonitor** - Monitors individual API endpoints
3. **MaintenanceScheduler** - Manages scheduled maintenance tasks
4. **AlertNotificationManager** - Handles alert configuration and notifications

## Data Flow

```
┌─────────────────┐    ┌──────────────────┐    ┌────────────────────┐
│  API Endpoints  │───▶│  Monitoring Data │───▶│  Visualization     │
└─────────────────┘    │  Collection      │    │  Components        │
                       └──────────────────┘    └────────────────────┘
                                │                      │
                                ▼                      ▼
                       ┌──────────────────┐    ┌────────────────────┐
                       │  Alert Engine    │    │  System Health     │
                       └──────────────────┘    │  Dashboard         │
                                │              └────────────────────┘
                                ▼
                       ┌──────────────────┐
                       │  Notification    │
                       │  System          │
                       └──────────────────┘
```

## Component Implementation Details

### 1. SystemHealthPanel Component

The SystemHealthPanel component provides an overview of the system's current health status.

#### Props Interface
```typescript
interface SystemHealthPanelProps {
  refreshInterval?: number; // Refresh interval in milliseconds (default: 30000)
  showDetailedMetrics?: boolean; // Whether to show detailed metrics
  onHealthChange?: (healthStatus: HealthStatus) => void; // Callback when health status changes
}
```

#### State Interface
```typescript
interface SystemHealthState {
  overallStatus: 'healthy' | 'warning' | 'critical';
  uptime: number; // System uptime in seconds
  cpuUsage: number; // CPU usage percentage
  memoryUsage: number; // Memory usage percentage
  diskUsage: number; // Disk usage percentage
  activeConnections: number; // Number of active connections
  responseTime: number; // Average response time in ms
  errorRate: number; // Error rate percentage
  lastUpdated: Date; // Last update timestamp
}
```

#### Implementation
```tsx
import React, { useState, useEffect } from 'react';
import { Card, Statistic, Row, Col, Progress, Alert } from 'antd';
import { fetchSystemHealth } from '../services/monitoringService';

const SystemHealthPanel: React.FC<SystemHealthPanelProps> = ({ 
  refreshInterval = 30000,
  showDetailedMetrics = false,
  onHealthChange
}) => {
  const [healthData, setHealthData] = useState<SystemHealthState>({
    overallStatus: 'healthy',
    uptime: 0,
    cpuUsage: 0,
    memoryUsage: 0,
    diskUsage: 0,
    activeConnections: 0,
    responseTime: 0,
    errorRate: 0,
    lastUpdated: new Date()
  });
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const data = await fetchSystemHealth();
        setHealthData(data);
        if (onHealthChange) {
          onHealthChange(data.overallStatus);
        }
      } catch (error) {
        console.error('Failed to fetch system health:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    const intervalId = setInterval(fetchData, refreshInterval);
    
    return () => clearInterval(intervalId);
  }, [refreshInterval, onHealthChange]);

  const getStatusColor = (status: string): string => {
    switch (status) {
      case 'healthy': return '#52c41a';
      case 'warning': return '#faad14';
      case 'critical': return '#ff4d4f';
      default: return '#d9d9d9';
    }
  };

  const formatUptime = (seconds: number): string => {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    
    if (days > 0) {
      return `${days}d ${hours}h ${minutes}m`;
    } else if (hours > 0) {
      return `${hours}h ${minutes}m`;
    } else {
      return `${minutes}m`;
    }
  };

  return (
    <Card 
      title="System Health" 
      loading={loading}
      extra={
        <span style={{ color: getStatusColor(healthData.overallStatus) }}>
          {healthData.overallStatus.toUpperCase()}
        </span>
      }
    >
      <Row gutter={16}>
        <Col span={8}>
          <Statistic title="Uptime" value={formatUptime(healthData.uptime)} />
        </Col>
        <Col span={8}>
          <Statistic title="Response Time" value={healthData.responseTime} suffix="ms" />
        </Col>
        <Col span={8}>
          <Statistic title="Error Rate" value={healthData.errorRate} suffix="%" />
        </Col>
      </Row>
      
      {showDetailedMetrics && (
        <>
          <div style={{ marginTop: 24 }}>
            <h4>CPU Usage</h4>
            <Progress 
              percent={healthData.cpuUsage} 
              status={healthData.cpuUsage > 80 ? 'exception' : 'normal'} 
              showInfo 
            />
          </div>
          
          <div style={{ marginTop: 16 }}>
            <h4>Memory Usage</h4>
            <Progress 
              percent={healthData.memoryUsage} 
              status={healthData.memoryUsage > 80 ? 'exception' : 'normal'} 
              showInfo 
            />
          </div>
          
          <div style={{ marginTop: 16 }}>
            <h4>Disk Usage</h4>
            <Progress 
              percent={healthData.diskUsage} 
              status={healthData.diskUsage > 90 ? 'exception' : 'normal'} 
              showInfo 
            />
          </div>
          
          <div style={{ marginTop: 16 }}>
            <h4>Active Connections</h4>
            <Statistic value={healthData.activeConnections} />
          </div>
        </>
      )}
      
      <div style={{ marginTop: 16, fontSize: 12, color: '#999' }}>
        Last updated: {healthData.lastUpdated.toLocaleString()}
      </div>
    </Card>
  );
};

export default SystemHealthPanel;
```

### 2. EndpointMonitor Component

The EndpointMonitor component tracks the performance and availability of individual API endpoints.

#### Props Interface
```typescript
interface EndpointMonitorProps {
  endpointId: string; // Unique identifier for the endpoint
  endpointUrl: string; // URL of the endpoint
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH'; // HTTP method
  refreshInterval?: number; // Refresh interval in milliseconds
  thresholds?: {
    responseTimeWarning?: number; // Response time threshold for warning (ms)
    responseTimeCritical?: number; // Response time threshold for critical (ms)
    errorRateWarning?: number; // Error rate threshold for warning (%)
    errorRateCritical?: number; // Error rate threshold for critical (%)
  };
}
```

#### State Interface
```typescript
interface EndpointMonitorState {
  status: 'up' | 'down' | 'degraded';
  responseTime: number; // Current response time in ms
  averageResponseTime: number; // Average response time over last hour
  errorRate: number; // Error rate percentage
  availability: number; // Availability percentage
  lastChecked: Date; // Last check timestamp
  history: {
    timestamp: Date;
    responseTime: number;
    success: boolean;
  }[];
}
```

#### Implementation
```tsx
import React, { useState, useEffect } from 'react';
import { Card, Statistic, Progress, Timeline, Tag, Space } from 'antd';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { fetchEndpointMetrics } from '../services/monitoringService';

const EndpointMonitor: React.FC<EndpointMonitorProps> = ({ 
  endpointId,
  endpointUrl,
  method = 'GET',
  refreshInterval = 60000,
  thresholds = {
    responseTimeWarning: 500,
    responseTimeCritical: 1000,
    errorRateWarning: 5,
    errorRateCritical: 10
  }
}) => {
  const [metrics, setMetrics] = useState<EndpointMonitorState>({
    status: 'up',
    responseTime: 0,
    averageResponseTime: 0,
    errorRate: 0,
    availability: 100,
    lastChecked: new Date(),
    history: []
  });
  const [loading, setLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const data = await fetchEndpointMetrics(endpointId);
        setMetrics(data);
      } catch (error) {
        console.error('Failed to fetch endpoint metrics:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    const intervalId = setInterval(fetchData, refreshInterval);
    
    return () => clearInterval(intervalId);
  }, [endpointId, refreshInterval]);

  const getStatusColor = (status: string): string => {
    switch (status) {
      case 'up': return '#52c41a';
      case 'degraded': return '#faad14';
      case 'down': return '#ff4d4f';
      default: return '#d9d9d9';
    }
  };

  const getResponseTimeStatus = (responseTime: number): string => {
    if (responseTime > thresholds.responseTimeCritical!) {
      return 'critical';
    } else if (responseTime > thresholds.responseTimeWarning!) {
      return 'warning';
    }
    return 'normal';
  };

  const getErrorRateStatus = (errorRate: number): string => {
    if (errorRate > thresholds.errorRateCritical!) {
      return 'critical';
    } else if (errorRate > thresholds.errorRateWarning!) {
      return 'warning';
    }
    return 'normal';
  };

  // Prepare data for chart
  const chartData = metrics.history.slice(-24).map(item => ({
    time: item.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    responseTime: item.responseTime,
    success: item.success ? 1 : 0
  }));

  return (
    <Card 
      title={
        <Space>
          <Tag color={getStatusColor(metrics.status)}>
            {metrics.status.toUpperCase()}
          </Tag>
          {method} {endpointUrl}
        </Space>
      }
      loading={loading}
    >
      <Row gutter={16}>
        <Col span={8}>
          <Statistic 
            title="Response Time" 
            value={metrics.responseTime} 
            suffix="ms"
            valueStyle={{
              color: getResponseTimeStatus(metrics.responseTime) === 'critical' ? '#ff4d4f' :
                     getResponseTimeStatus(metrics.responseTime) === 'warning' ? '#faad14' : '#52c41a'
            }}
          />
        </Col>
        <Col span={8}>
          <Statistic 
            title="Error Rate" 
            value={metrics.errorRate} 
            suffix="%"
            valueStyle={{
              color: getErrorRateStatus(metrics.errorRate) === 'critical' ? '#ff4d4f' :
                     getErrorRateStatus(metrics.errorRate) === 'warning' ? '#faad14' : '#52c41a'
            }}
          />
        </Col>
        <Col span={8}>
          <Statistic 
            title="Availability" 
            value={metrics.availability} 
            suffix="%"
            valueStyle={{
              color: metrics.availability < 99 ? '#ff4d4f' :
                     metrics.availability < 99.9 ? '#faad14' : '#52c41a'
            }}
          />
        </Col>
      </Row>
      
      <div style={{ marginTop: 24 }}>
        <h4>Response Time History (Last 24 Checks)</h4>
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="time" />
            <YAxis />
            <Tooltip />
            <Line 
              type="monotone" 
              dataKey="responseTime" 
              stroke="#8884d8" 
              strokeWidth={2}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      
      <div style={{ marginTop: 16 }}>
        <h4>Recent Activity</h4>
        <Timeline>
          {metrics.history.slice(-5).reverse().map((item, index) => (
            <Timeline.Item 
              key={index} 
              color={item.success ? 'green' : 'red'}
            >
              {item.success ? 'Success' : 'Failure'} - {item.responseTime}ms at {item.timestamp.toLocaleTimeString()}
            </Timeline.Item>
          ))}
        </Timeline>
      </div>
      
      <div style={{ marginTop: 16, fontSize: 12, color: '#999' }}>
        Last checked: {metrics.lastChecked.toLocaleString()}
      </div>
    </Card>
  );
};

export default EndpointMonitor;
```

### 3. MaintenanceScheduler Component

The MaintenanceScheduler component allows users to create, view, and manage scheduled maintenance tasks.

#### Props Interface
```typescript
interface MaintenanceSchedulerProps {
  onTaskCreated?: (task: MaintenanceTask) => void;
  onTaskUpdated?: (task: MaintenanceTask) => void;
  onTaskDeleted?: (taskId: string) => void;
}
```

#### Types
```typescript
interface MaintenanceTask {
  id: string;
  title: string;
  description: string;
  scheduledTime: Date;
  duration: number; // Duration in minutes
  affectedServices: string[]; // List of affected service names
  priority: 'low' | 'medium' | 'high' | 'critical';
  status: 'scheduled' | 'in-progress' | 'completed' | 'cancelled';
  createdBy: string;
  createdAt: Date;
  updatedAt: Date;
  approvalRequired: boolean;
  approvedBy?: string;
  approvedAt?: Date;
}

interface MaintenanceSchedule {
  tasks: MaintenanceTask[];
  recurringTasks: RecurringTask[];
}

interface RecurringTask {
  id: string;
  title: string;
  description: string;
  recurrencePattern: 'daily' | 'weekly' | 'monthly' | 'custom';
  customRecurrence?: string; // Cron expression for custom recurrence
  startTime: Date;
  duration: number; // Duration in minutes
  affectedServices: string[];
  priority: 'low' | 'medium' | 'high' | 'critical';
  active: boolean;
}
```

#### Implementation
```tsx
import React, { useState, useEffect } from 'react';
import { 
  Card, Table, Button, Modal, Form, Input, Select, DatePicker, TimePicker, 
  Tag, Space, Badge, Popconfirm, message 
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, CheckCircleOutlined, ClockCircleOutlined } from '@ant-design/icons';
import { 
  createMaintenanceTask, 
  updateMaintenanceTask, 
  deleteMaintenanceTask, 
  fetchMaintenanceSchedule 
} from '../services/maintenanceService';
import moment from 'moment';

const { Option } = Select;
const { TextArea } = Input;

const MaintenanceScheduler: React.FC<MaintenanceSchedulerProps> = ({ 
  onTaskCreated,
  onTaskUpdated,
  onTaskDeleted
}) => {
  const [tasks, setTasks] = useState<MaintenanceTask[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [modalVisible, setModalVisible] = useState<boolean>(false);
  const [editingTask, setEditingTask] = useState<MaintenanceTask | null>(null);
  const [form] = Form.useForm();

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const schedule = await fetchMaintenanceSchedule();
        setTasks(schedule.tasks);
      } catch (error) {
        console.error('Failed to fetch maintenance schedule:', error);
        message.error('Failed to load maintenance schedule');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  const handleCreateTask = () => {
    setEditingTask(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEditTask = (task: MaintenanceTask) => {
    setEditingTask(task);
    form.setFieldsValue({
      ...task,
      scheduledTime: moment(task.scheduledTime),
      duration: task.duration.toString()
    });
    setModalVisible(true);
  };

  const handleDeleteTask = async (taskId: string) => {
    try {
      await deleteMaintenanceTask(taskId);
      setTasks(tasks.filter(task => task.id !== taskId));
      if (onTaskDeleted) {
        onTaskDeleted(taskId);
      }
      message.success('Maintenance task deleted successfully');
    } catch (error) {
      console.error('Failed to delete maintenance task:', error);
      message.error('Failed to delete maintenance task');
    }
  };

  const handleModalOk = async () => {
    try {
      const values = await form.validateFields();
      const taskData: Omit<MaintenanceTask, 'id' | 'createdAt' | 'updatedAt' | 'createdBy'> = {
        title: values.title,
        description: values.description,
        scheduledTime: values.scheduledTime.toDate(),
        duration: parseInt(values.duration),
        affectedServices: values.affectedServices,
        priority: values.priority,
        status: 'scheduled',
        approvalRequired: values.approvalRequired,
        ...(values.approvalRequired && { approvedBy: undefined, approvedAt: undefined })
      };

      if (editingTask) {
        // Update existing task
        const updatedTask = await updateMaintenanceTask(editingTask.id, taskData);
        setTasks(tasks.map(task => task.id === editingTask.id ? updatedTask : task));
        if (onTaskUpdated) {
          onTaskUpdated(updatedTask);
        }
        message.success('Maintenance task updated successfully');
      } else {
        // Create new task
        const newTask = await createMaintenanceTask(taskData);
        setTasks([...tasks, newTask]);
        if (onTaskCreated) {
          onTaskCreated(newTask);
        }
        message.success('Maintenance task created successfully');
      }
      
      setModalVisible(false);
    } catch (error) {
      console.error('Failed to save maintenance task:', error);
      message.error('Failed to save maintenance task');
    }
  };

  const handleModalCancel = () => {
    setModalVisible(false);
  };

  const getStatusTag = (status: MaintenanceTask['status']) => {
    const statusMap = {
      scheduled: { color: 'blue', icon: <ClockCircleOutlined /> },
      'in-progress': { color: 'orange', icon: <ClockCircleOutlined /> },
      completed: { color: 'green', icon: <CheckCircleOutlined /> },
      cancelled: { color: 'red', icon: <DeleteOutlined /> }
    };
    
    const { color, icon } = statusMap[status];
    return <Tag icon={icon} color={color}>{status}</Tag>;
  };

  const getPriorityTag = (priority: MaintenanceTask['priority']) => {
    const priorityMap = {
      low: 'default',
      medium: 'blue',
      high: 'orange',
      critical: 'red'
    };
    
    return <Tag color={priorityMap[priority]}>{priority}</Tag>;
  };

  const columns = [
    {
      title: 'Title',
      dataIndex: 'title',
      key: 'title',
      render: (text: string, record: MaintenanceTask) => (
        <Space>
          {getStatusTag(record.status)}
          {text}
        </Space>
      )
    },
    {
      title: 'Scheduled Time',
      dataIndex: 'scheduledTime',
      key: 'scheduledTime',
      render: (time: Date) => moment(time).format('YYYY-MM-DD HH:mm')
    },
    {
      title: 'Duration',
      dataIndex: 'duration',
      key: 'duration',
      render: (duration: number) => `${duration} min`
    },
    {
      title: 'Priority',
      dataIndex: 'priority',
      key: 'priority',
      render: (priority: MaintenanceTask['priority']) => getPriorityTag(priority)
    },
    {
      title: 'Affected Services',
      dataIndex: 'affectedServices',
      key: 'affectedServices',
      render: (services: string[]) => (
        <Space size={[0, 8]} wrap>
          {services.map(service => (
            <Tag key={service}>{service}</Tag>
          ))}
        </Space>
      )
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_: any, record: MaintenanceTask) => (
        <Space>
          <Button 
            icon={<EditOutlined />} 
            onClick={() => handleEditTask(record)}
            disabled={record.status !== 'scheduled'}
          >
            Edit
          </Button>
          <Popconfirm
            title="Are you sure you want to delete this maintenance task?"
            onConfirm={() => handleDeleteTask(record.id)}
            okText="Yes"
            cancelText="No"
          >
            <Button 
              icon={<DeleteOutlined />} 
              danger
              disabled={record.status !== 'scheduled'}
            >
              Delete
            </Button>
          </Popconfirm>
        </Space>
      )
    }
  ];

  return (
    <Card 
      title="Maintenance Scheduler" 
      extra={
        <Button 
          type="primary" 
          icon={<PlusOutlined />} 
          onClick={handleCreateTask}
        >
          Schedule Maintenance
        </Button>
      }
    >
      <Table
        columns={columns}
        dataSource={tasks}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
      
      <Modal
        title={editingTask ? 'Edit Maintenance Task' : 'Schedule Maintenance Task'}
        visible={modalVisible}
        onOk={handleModalOk}
        onCancel={handleModalCancel}
        width={700}
      >
        <Form form={form} layout="vertical">
          <Form.Item
            name="title"
            label="Title"
            rules={[{ required: true, message: 'Please enter a title' }]}
          >
            <Input placeholder="Enter maintenance task title" />
          </Form.Item>
          
          <Form.Item
            name="description"
            label="Description"
            rules={[{ required: true, message: 'Please enter a description' }]}
          >
            <TextArea rows={4} placeholder="Enter maintenance task description" />
          </Form.Item>
          
          <Form.Item
            label="Scheduled Time"
            required
          >
            <Space>
              <Form.Item
                name="scheduledTime"
                noStyle
                rules={[{ required: true, message: 'Please select a date and time' }]}
              >
                <DatePicker 
                  showTime 
                  format="YYYY-MM-DD HH:mm" 
                  placeholder="Select date and time"
                  style={{ width: 200 }}
                />
              </Form.Item>
            </Space>
          </Form.Item>
          
          <Form.Item
            name="duration"
            label="Duration (minutes)"
            rules={[{ required: true, message: 'Please enter duration' }]}
          >
            <Input type="number" min={1} placeholder="Enter duration in minutes" />
          </Form.Item>
          
          <Form.Item
            name="affectedServices"
            label="Affected Services"
            rules={[{ required: true, message: 'Please select affected services' }]}
          >
            <Select mode="tags" placeholder="Select or add affected services">
              <Option value="api">API Gateway</Option>
              <Option value="database">Database</Option>
              <Option value="cache">Cache</Option>
              <Option value="storage">Storage</Option>
              <Option value="auth">Authentication</Option>
            </Select>
          </Form.Item>
          
          <Form.Item
            name="priority"
            label="Priority"
            rules={[{ required: true, message: 'Please select priority' }]}
            initialValue="medium"
          >
            <Select>
              <Option value="low">Low</Option>
              <Option value="medium">Medium</Option>
              <Option value="high">High</Option>
              <Option value="critical">Critical</Option>
            </Select>
          </Form.Item>
          
          <Form.Item
            name="approvalRequired"
            label="Approval Required"
            valuePropName="checked"
            initialValue={false}
          >
            <Input type="checkbox" />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default MaintenanceScheduler;
```

### 4. AlertNotificationManager Component

The AlertNotificationManager component handles the configuration of alert thresholds and notification channels.

#### Props Interface
```typescript
interface AlertNotificationManagerProps {
  onAlertConfigChanged?: (config: AlertConfiguration) => void;
}
```

#### Types
```typescript
interface AlertConfiguration {
  id: string;
  name: string;
  description: string;
  condition: AlertCondition;
  notificationChannels: NotificationChannel[];
  enabled: boolean;
  createdAt: Date;
  updatedAt: Date;
}

interface AlertCondition {
  metric: 'response_time' | 'error_rate' | 'availability' | 'cpu_usage' | 'memory_usage' | 'disk_usage';
  operator: 'greater_than' | 'less_than' | 'equals' | 'not_equals';
  threshold: number;
  duration: number; // Duration in seconds that condition must be true before alerting
}

interface NotificationChannel {
  id: string;
  type: 'email' | 'sms' | 'webhook' | 'slack' | 'teams';
  destination: string; // Email address, phone number, webhook URL, etc.
  enabled: boolean;
}
```

#### Implementation
```tsx
import React, { useState, useEffect } from 'react';
import { 
  Card, Table, Button, Modal, Form, Input, Select, Switch, 
  Tag, Space, Popconfirm, message, InputNumber 
} from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, CheckOutlined, CloseOutlined } from '@ant-design/icons';
import { 
  createAlertConfig, 
  updateAlertConfig, 
  deleteAlertConfig, 
  fetchAlertConfigs 
} from '../services/alertService';

const { Option } = Select;
const { TextArea } = Input;

const AlertNotificationManager: React.FC<AlertNotificationManagerProps> = ({ 
  onAlertConfigChanged
}) => {
  const [configs, setConfigs] = useState<AlertConfiguration[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [modalVisible, setModalVisible] = useState<boolean>(false);
  const [editingConfig, setEditingConfig] = useState<AlertConfiguration | null>(null);
  const [form] = Form.useForm();

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const alertConfigs = await fetchAlertConfigs();
        setConfigs(alertConfigs);
      } catch (error) {
        console.error('Failed to fetch alert configurations:', error);
        message.error('Failed to load alert configurations');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  const handleCreateConfig = () => {
    setEditingConfig(null);
    form.resetFields();
    setModalVisible(true);
  };

  const handleEditConfig = (config: AlertConfiguration) => {
    setEditingConfig(config);
    form.setFieldsValue({
      ...config,
      condition: {
        ...config.condition,
        threshold: config.condition.threshold.toString()
      }
    });
    setModalVisible(true);
  };

  const handleDeleteConfig = async (configId: string) => {
    try {
      await deleteAlertConfig(configId);
      setConfigs(configs.filter(config => config.id !== configId));
      message.success('Alert configuration deleted successfully');
    } catch (error) {
      console.error('Failed to delete alert configuration:', error);
      message.error('Failed to delete alert configuration');
    }
  };

  const handleModalOk = async () => {
    try {
      const values = await form.validateFields();
      const configData: Omit<AlertConfiguration, 'id' | 'createdAt' | 'updatedAt'> = {
        name: values.name,
        description: values.description,
        condition: {
          metric: values['condition.metric'],
          operator: values['condition.operator'],
          threshold: parseFloat(values['condition.threshold']),
          duration: values['condition.duration']
        },
        notificationChannels: values.notificationChannels || [],
        enabled: values.enabled
      };

      if (editingConfig) {
        // Update existing config
        const updatedConfig = await updateAlertConfig(editingConfig.id, configData);
        setConfigs(configs.map(config => config.id === editingConfig.id ? updatedConfig : config));
        if (onAlertConfigChanged) {
          onAlertConfigChanged(updatedConfig);
        }
        message.success('Alert configuration updated successfully');
      } else {
        // Create new config
        const newConfig = await createAlertConfig(configData);
        setConfigs([...configs, newConfig]);
        if (onAlertConfigChanged) {
          onAlertConfigChanged(newConfig);
        }
        message.success('Alert configuration created successfully');
      }
      
      setModalVisible(false);
    } catch (error) {
      console.error('Failed to save alert configuration:', error);
      message.error('Failed to save alert configuration');
    }
  };

  const handleModalCancel = () => {
    setModalVisible(false);
  };

  const getMetricLabel = (metric: string) => {
    const metricLabels: Record<string, string> = {
      response_time: 'Response Time',
      error_rate: 'Error Rate',
      availability: 'Availability',
      cpu_usage: 'CPU Usage',
      memory_usage: 'Memory Usage',
      disk_usage: 'Disk Usage'
    };
    return metricLabels[metric] || metric;
  };

  const getOperatorLabel = (operator: string) => {
    const operatorLabels: Record<string, string> = {
      greater_than: '>',
      less_than: '<',
      equals: '=',
      not_equals: '!='
    };
    return operatorLabels[operator] || operator;
  };

  const columns = [
    {
      title: 'Name',
      dataIndex: 'name',
      key: 'name'
    },
    {
      title: 'Condition',
      key: 'condition',
      render: (_: any, record: AlertConfiguration) => (
        <span>
          {getMetricLabel(record.condition.metric)} {getOperatorLabel(record.condition.operator)} {record.condition.threshold}
          {record.condition.metric === 'response_time' && 'ms'}
          {['error_rate', 'availability', 'cpu_usage', 'memory_usage', 'disk_usage'].includes(record.condition.metric) && '%'}
          {' for '} {record.condition.duration}s
        </span>
      )
    },
    {
      title: 'Channels',
      dataIndex: 'notificationChannels',
      key: 'notificationChannels',
      render: (channels: NotificationChannel[]) => (
        <Space size={[0, 8]} wrap>
          {channels.map(channel => (
            <Tag key={channel.id}>{channel.type}</Tag>
          ))}
        </Space>
      )
    },
    {
      title: 'Status',
      dataIndex: 'enabled',
      key: 'enabled',
      render: (enabled: boolean) => (
        <Tag icon={enabled ? <CheckOutlined /> : <CloseOutlined />} color={enabled ? 'success' : 'error'}>
          {enabled ? 'Enabled' : 'Disabled'}
        </Tag>
      )
    },
    {
      title: 'Actions',
      key: 'actions',
      render: (_: any, record: AlertConfiguration) => (
        <Space>
          <Button 
            icon={<EditOutlined />} 
            onClick={() => handleEditConfig(record)}
          >
            Edit
          </Button>
          <Popconfirm
            title="Are you sure you want to delete this alert configuration?"
            onConfirm={() => handleDeleteConfig(record.id)}
            okText="Yes"
            cancelText="No"
          >
            <Button 
              icon={<DeleteOutlined />} 
              danger
            >
              Delete
            </Button>
          </Popconfirm>
        </Space>
      )
    }
  ];

  return (
    <Card 
      title="Alert & Notification Manager" 
      extra={
        <Button 
          type="primary" 
          icon={<PlusOutlined />} 
          onClick={handleCreateConfig}
        >
          Create Alert
        </Button>
      }
    >
      <Table
        columns={columns}
        dataSource={configs}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
      
      <Modal
        title={editingConfig ? 'Edit Alert Configuration' : 'Create Alert Configuration'}
        visible={modalVisible}
        onOk={handleModalOk}
        onCancel={handleModalCancel}
        width={800}
      >
        <Form form={form} layout="vertical">
          <Form.Item
            name="name"
            label="Alert Name"
            rules={[{ required: true, message: 'Please enter an alert name' }]}
          >
            <Input placeholder="Enter alert name" />
          </Form.Item>
          
          <Form.Item
            name="description"
            label="Description"
          >
            <TextArea rows={3} placeholder="Enter alert description" />
          </Form.Item>
          
          <Form.Item label="Condition">
            <Space>
              <Form.Item
                name={['condition', 'metric']}
                noStyle
                rules={[{ required: true, message: 'Please select a metric' }]}
              >
                <Select style={{ width: 180 }} placeholder="Select metric">
                  <Option value="response_time">Response Time</Option>
                  <Option value="error_rate">Error Rate</Option>
                  <Option value="availability">Availability</Option>
                  <Option value="cpu_usage">CPU Usage</Option>
                  <Option value="memory_usage">Memory Usage</Option>
                  <Option value="disk_usage">Disk Usage</Option>
                </Select>
              </Form.Item>
              
              <Form.Item
                name={['condition', 'operator']}
                noStyle
                rules={[{ required: true, message: 'Please select an operator' }]}
              >
                <Select style={{ width: 120 }} placeholder="Select operator">
                  <Option value="greater_than">{'>'}</Option>
                  <Option value="less_than">{'<'}</Option>
                  <Option value="equals">{'='}</Option>
                  <Option value="not_equals">{'!='}</Option>
                </Select>
              </Form.Item>
              
              <Form.Item
                name={['condition', 'threshold']}
                noStyle
                rules={[{ required: true, message: 'Please enter a threshold' }]}
              >
                <InputNumber min={0} step={0.1} placeholder="Threshold" style={{ width: 120 }} />
              </Form.Item>
              
              <Form.Item
                name={['condition', 'duration']}
                noStyle
                rules={[{ required: true, message: 'Please enter duration' }]}
              >
                <InputNumber min={1} placeholder="Duration (s)" style={{ width: 120 }} />
              </Form.Item>
            </Space>
          </Form.Item>
          
          <Form.Item
            name="notificationChannels"
            label="Notification Channels"
          >
            {/* Simplified for brevity - would include channel configuration */}
            <Input.TextArea rows={3} placeholder="Configure notification channels (JSON format)" />
          </Form.Item>
          
          <Form.Item
            name="enabled"
            label="Enable Alert"
            valuePropName="checked"
            initialValue={true}
          >
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default AlertNotificationManager;
```

## Integration Points

### API Performance Dashboard Integration

The API performance dashboard integrates with the visualization components developed in Stage 7. The dashboard uses the `VisualizationContext` to access charting capabilities and display API performance metrics.

Key integration points:
- Uses `PerformanceChart` component from Stage 7 for displaying response time trends
- Leverages `MetricCard` component for displaying key performance indicators
- Integrates with `TimeRangeSelector` for customizable time ranges

### Maintenance Task Approval Workflow

The maintenance scheduler integrates with the workflow engine from Stage 5 to handle approval processes for high-priority maintenance tasks.

Integration implementation:
```typescript
// In MaintenanceScheduler component
const handleApprovalSubmit = async (taskId: string, approverId: string) => {
  try {
    // Create workflow instance for maintenance approval
    const workflowInstance = await createWorkflowInstance({
      workflowType: 'maintenance_approval',
      inputData: {
        taskId,
        approverId,
        taskDetails: tasks.find(t => t.id === taskId)
      }
    });
    
    // Start the approval workflow
    await startWorkflow(workflowInstance.id);
    
    message.success('Approval request submitted successfully');
  } catch (error) {
    console.error('Failed to submit approval request:', error);
    message.error('Failed to submit approval request');
  }
};
```

### System Log Analysis Integration

The system monitoring components integrate with the audit logging system from Stage 2 to provide contextual information about system events.

Integration implementation:
```typescript
// In SystemHealthPanel component
useEffect(() => {
  const fetchRelatedLogs = async () => {
    if (healthData.overallStatus === 'critical' || healthData.overallStatus === 'warning') {
      try {
        const logs = await fetchAuditLogs({
          eventType: 'system_event',
          severity: healthData.overallStatus === 'critical' ? ['error', 'critical'] : ['warning', 'error', 'critical'],
          startTime: new Date(Date.now() - 3600000), // Last hour
          endTime: new Date()
        });
        
        setRelatedLogs(logs);
      } catch (error) {
        console.error('Failed to fetch related logs:', error);
      }
    }
  };
  
  fetchRelatedLogs();
}, [healthData.overallStatus]);
```

### Scheduled Task Management Integration

The maintenance scheduler integrates with the task scheduling system from Stage 6 to execute maintenance tasks at the scheduled time.

Integration implementation:
```typescript
// When creating a maintenance task
const createMaintenanceTask = async (taskData: Omit<MaintenanceTask, 'id' | 'createdAt' | 'updatedAt' | 'createdBy'>) => {
  // Create the maintenance task record
  const task = await api.post('/maintenance/tasks', taskData);
  
  // Schedule the execution using the task scheduler
  await scheduleTask({
    taskId: `maintenance_${task.id}`,
    taskType: 'execute_maintenance',
    payload: { maintenanceTaskId: task.id },
    scheduledTime: task.scheduledTime,
    recurrence: null // One-time execution
  });
  
  return task;
};
```

## Testing Strategy

### Unit Tests

Each component should have comprehensive unit tests covering:
- Component rendering with different props
- State management and updates
- Event handling
- Error handling

Example test for SystemHealthPanel:
```typescript
// systemHealthPanel.test.tsx
import React from 'react';
import { render, waitFor } from '@testing-library/react';
import SystemHealthPanel from './SystemHealthPanel';
import { fetchSystemHealth } from '../services/monitoringService';

jest.mock('../services/monitoringService');

describe('SystemHealthPanel', () => {
  beforeEach(() => {
    (fetchSystemHealth as jest.Mock).mockResolvedValue({
      overallStatus: 'healthy',
      uptime: 3600,
      cpuUsage: 45,
      memoryUsage: 60,
      diskUsage: 70,
      activeConnections: 120,
      responseTime: 150,
      errorRate: 0.5,
      lastUpdated: new Date()
    });
  });

  it('renders system health metrics correctly', async () => {
    const { getByText } = render(<SystemHealthPanel />);
    
    await waitFor(() => {
      expect(getByText('System Health')).toBeInTheDocument();
      expect(getByText('HEALTHY')).toBeInTheDocument();
      expect(getByText('150')).toBeInTheDocument(); // Response time
      expect(getByText('0.5')).toBeInTheDocument(); // Error rate
    });
  });
});
```

### Integration Tests

Integration tests should verify:
- Data flow between components and services
- Integration with external systems (APIs, databases)
- End-to-end user workflows

### E2E Tests

E2E tests should cover critical user journeys:
- Creating a maintenance task
- Configuring alert notifications
- Viewing system health metrics
- Monitoring API endpoints

## Deployment Considerations

### Environment Variables

The system monitoring implementation uses the following environment variables:

- `REACT_APP_MONITORING_API_URL`: Base URL for the monitoring API
- `REACT_APP_REFRESH_INTERVAL`: Default refresh interval for monitoring data (milliseconds)
- `REACT_APP_ALERT_NOTIFICATION_ENABLED`: Whether alert notifications are enabled

### Performance Optimization

- Implement data caching to reduce API calls
- Use virtualized lists for large datasets
- Implement lazy loading for non-critical components
- Optimize chart rendering with memoization

### Security Considerations

- Ensure all API calls use authenticated requests
- Implement proper authorization checks for maintenance operations
- Sanitize all user inputs to prevent XSS attacks
- Use HTTPS for all communications

## Conclusion

The system monitoring implementation provides comprehensive visibility into API performance and system health. The modular architecture allows for easy extension and maintenance, while the integration points ensure seamless operation with other system components.