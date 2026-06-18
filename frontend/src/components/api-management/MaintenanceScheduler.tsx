import React, { useState, useEffect } from 'react';
import { 
  Card, 
  Table, 
  Button, 
  Modal, 
  Form, 
  Input, 
  Select, 
  DatePicker, 
  TimePicker, 
  Switch, 
  Space, 
  Tag, 
  message,
  Typography,
  Row,
  Col,
  Statistic,
  Progress
} from 'antd';
import { 
  PlusOutlined, 
  EditOutlined, 
  DeleteOutlined, 
  PlayCircleOutlined, 
  PauseCircleOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  ExclamationCircleOutlined
} from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import moment from 'moment';

const { Title, Text } = Typography;
const { Option } = Select;

// Types
interface MaintenanceTask {
  id: string;
  name: string;
  description: string;
  type: 'database_backup' | 'system_update' | 'cache_clear' | 'log_rotation' | 'custom';
  scheduleType: 'one_time' | 'recurring';
  status: 'pending' | 'scheduled' | 'in_progress' | 'completed' | 'failed' | 'cancelled';
  priority: 'low' | 'medium' | 'high' | 'critical';
  recurrencePattern?: {
    frequency: 'daily' | 'weekly' | 'monthly' | 'yearly';
    interval: number;
    daysOfWeek?: number[]; // 0-6 (Sunday-Saturday)
    dayOfMonth?: number;
    month?: number;
  };
  scheduledTime?: string; // ISO string
  startTime?: string; // ISO string
  endTime?: string; // ISO string
  durationEstimate?: number; // minutes
  requiresApproval: boolean;
  approver?: string;
  notificationChannels: ('email' | 'sms' | 'webhook' | 'in_app')[];
  createdAt: string;
  updatedAt: string;
}

interface CreateMaintenanceTaskForm {
  name: string;
  description: string;
  type: MaintenanceTask['type'];
  scheduleType: MaintenanceTask['scheduleType'];
  priority: MaintenanceTask['priority'];
  scheduledTime?: string;
  recurrencePattern?: MaintenanceTask['recurrencePattern'];
  requiresApproval: boolean;
  notificationChannels: MaintenanceTask['notificationChannels'];
}

// Mock data
const mockTasks: MaintenanceTask[] = [
  {
    id: 'task-1',
    name: 'Weekly Database Backup',
    description: 'Full backup of production database',
    type: 'database_backup',
    scheduleType: 'recurring',
    status: 'scheduled',
    priority: 'high',
    recurrencePattern: {
      frequency: 'weekly',
      interval: 1,
      daysOfWeek: [0] // Sunday
    },
    scheduledTime: moment().add(2, 'days').toISOString(),
    requiresApproval: true,
    approver: 'admin@example.com',
    notificationChannels: ['email', 'in_app'],
    createdAt: moment().subtract(1, 'week').toISOString(),
    updatedAt: moment().subtract(1, 'week').toISOString()
  },
  {
    id: 'task-2',
    name: 'System Security Update',
    description: 'Apply latest security patches',
    type: 'system_update',
    scheduleType: 'one_time',
    status: 'pending',
    priority: 'critical',
    scheduledTime: moment().add(1, 'hour').toISOString(),
    requiresApproval: true,
    notificationChannels: ['email', 'sms'],
    createdAt: moment().subtract(2, 'days').toISOString(),
    updatedAt: moment().subtract(2, 'days').toISOString()
  },
  {
    id: 'task-3',
    name: 'Cache Clear - Production',
    description: 'Clear application cache to resolve performance issues',
    type: 'cache_clear',
    scheduleType: 'one_time',
    status: 'completed',
    priority: 'medium',
    startTime: moment().subtract(1, 'day').toISOString(),
    endTime: moment().subtract(1, 'day').add(15, 'minutes').toISOString(),
    durationEstimate: 15,
    requiresApproval: false,
    notificationChannels: ['in_app'],
    createdAt: moment().subtract(1, 'day').toISOString(),
    updatedAt: moment().subtract(1, 'day').toISOString()
  }
];

const MaintenanceScheduler: React.FC = () => {
  const [tasks, setTasks] = useState<MaintenanceTask[]>(mockTasks);
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [editingTask, setEditingTask] = useState<MaintenanceTask | null>(null);
  const [form] = Form.useForm<CreateMaintenanceTaskForm>();
  
  // Stats
  const pendingTasks = tasks.filter(t => t.status === 'pending').length;
  const scheduledTasks = tasks.filter(t => t.status === 'scheduled').length;
  const inProgressTasks = tasks.filter(t => t.status === 'in_progress').length;
  const completedTasks = tasks.filter(t => t.status === 'completed').length;
  const failedTasks = tasks.filter(t => t.status === 'failed').length;
  
  const totalTasks = tasks.length;
  const completionRate = totalTasks > 0 ? Math.round((completedTasks / totalTasks) * 100) : 0;

  const handleCreateTask = () => {
    setEditingTask(null);
    form.resetFields();
    setIsModalVisible(true);
  };

  const handleEditTask = (task: MaintenanceTask) => {
    setEditingTask(task);
    form.setFieldsValue({
      name: task.name,
      description: task.description,
      type: task.type,
      scheduleType: task.scheduleType,
      priority: task.priority,
      scheduledTime: task.scheduledTime ? moment(task.scheduledTime) : undefined,
      requiresApproval: task.requiresApproval,
      notificationChannels: task.notificationChannels
    });
    setIsModalVisible(true);
  };

  const handleDeleteTask = async (id: string) => {
    try {
      // In a real app, this would call an API
      setTasks(tasks.filter(task => task.id !== id));
      message.success('Task deleted successfully');
    } catch (error) {
      message.error('Failed to delete task');
    }
  };

  const handleExecuteTask = async (id: string) => {
    try {
      // In a real app, this would call an API to execute the task
      setTasks(tasks.map(task => 
        task.id === id ? { ...task, status: 'in_progress', startTime: new Date().toISOString() } : task
      ));
      message.success('Task execution started');
    } catch (error) {
      message.error('Failed to start task execution');
    }
  };

  const handleCancelTask = async (id: string) => {
    try {
      // In a real app, this would call an API to cancel the task
      setTasks(tasks.map(task => 
        task.id === id ? { ...task, status: 'cancelled', endTime: new Date().toISOString() } : task
      ));
      message.success('Task cancelled successfully');
    } catch (error) {
      message.error('Failed to cancel task');
    }
  };

  const onFinish = async (values: CreateMaintenanceTaskForm) => {
    try {
      if (editingTask) {
        // Update existing task
        const updatedTask: MaintenanceTask = {
          ...editingTask,
          ...values,
          scheduledTime: values.scheduledTime ? moment(values.scheduledTime).toISOString() : undefined,
          updatedAt: new Date().toISOString()
        };
        setTasks(tasks.map(task => task.id === editingTask.id ? updatedTask : task));
        message.success('Task updated successfully');
      } else {
        // Create new task
        const newTask: MaintenanceTask = {
          id: `task-${Date.now()}`,
          ...values,
          scheduledTime: values.scheduledTime ? moment(values.scheduledTime).toISOString() : undefined,
          status: 'pending',
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString()
        };
        setTasks([...tasks, newTask]);
        message.success('Task created successfully');
      }
      setIsModalVisible(false);
    } catch (error) {
      message.error('Failed to save task');
    }
  };

  const getStatusTag = (status: MaintenanceTask['status']) => {
    const statusMap = {
      pending: { color: 'default', icon: <ClockCircleOutlined /> },
      scheduled: { color: 'blue', icon: <ClockCircleOutlined /> },
      in_progress: { color: 'processing', icon: <PlayCircleOutlined /> },
      completed: { color: 'success', icon: <CheckCircleOutlined /> },
      failed: { color: 'error', icon: <ExclamationCircleOutlined /> },
      cancelled: { color: 'warning', icon: <PauseCircleOutlined /> }
    };
    
    const { color, icon } = statusMap[status];
    return <Tag icon={icon} color={color}>{status.replace('_', ' ')}</Tag>;
  };

  const getTypeLabel = (type: MaintenanceTask['type']) => {
    const typeLabels = {
      database_backup: 'Database Backup',
      system_update: 'System Update',
      cache_clear: 'Cache Clear',
      log_rotation: 'Log Rotation',
      custom: 'Custom'
    };
    return typeLabels[type];
  };

  const getPriorityTag = (priority: MaintenanceTask['priority']) => {
    const priorityColors = {
      low: 'default',
      medium: 'blue',
      high: 'orange',
      critical: 'red'
    };
    return <Tag color={priorityColors[priority]}>{priority}</Tag>;
  };

  const columns: ColumnsType<MaintenanceTask> = [
    {
      title: 'Task Name',
      dataIndex: 'name',
      key: 'name',
      render: (text, record) => (
        <Space>
          <Text strong>{text}</Text>
          {record.requiresApproval && <Tag color="gold">Requires Approval</Tag>}
        </Space>
      )
    },
    {
      title: 'Type',
      dataIndex: 'type',
      key: 'type',
      render: (type) => getTypeLabel(type)
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status) => getStatusTag(status)
    },
    {
      title: 'Priority',
      dataIndex: 'priority',
      key: 'priority',
      render: (priority) => getPriorityTag(priority)
    },
    {
      title: 'Schedule',
      key: 'schedule',
      render: (_, record) => {
        if (record.scheduleType === 'one_time') {
          return record.scheduledTime ? moment(record.scheduledTime).format('YYYY-MM-DD HH:mm') : 'Not scheduled';
        } else if (record.recurrencePattern) {
          const { frequency, interval } = record.recurrencePattern;
          return `${interval} ${frequency}${interval > 1 ? 's' : ''}`;
        }
        return 'N/A';
      }
    },
    {
      title: 'Actions',
      key: 'actions',
      width: 200,
      render: (_, record) => (
        <Space>
          <Button 
            icon={<EditOutlined />} 
            size="small" 
            onClick={() => handleEditTask(record)}
          >
            Edit
          </Button>
          {record.status === 'pending' && (
            <Button 
              icon={<PlayCircleOutlined />} 
              size="small" 
              type="primary"
              onClick={() => handleExecuteTask(record.id)}
            >
              Execute
            </Button>
          )}
          {(record.status === 'pending' || record.status === 'scheduled') && (
            <Button 
              icon={<PauseCircleOutlined />} 
              size="small" 
              danger
              onClick={() => handleCancelTask(record.id)}
            >
              Cancel
            </Button>
          )}
          <Button 
            icon={<DeleteOutlined />} 
            size="small" 
            danger
            onClick={() => handleDeleteTask(record.id)}
          >
            Delete
          </Button>
        </Space>
      )
    }
  ];

  return (
    <div>
      <Title level={2}>Maintenance Task Scheduler</Title>
      <Text>
        Schedule and manage system maintenance tasks with approval workflows and notifications.
      </Text>
      
      {/* Stats */}
      <Row gutter={16} style={{ marginTop: '24px', marginBottom: '24px' }}>
        <Col span={4}>
          <Card>
            <Statistic title="Total Tasks" value={totalTasks} />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic title="Pending" value={pendingTasks} />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic title="Scheduled" value={scheduledTasks} />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic title="In Progress" value={inProgressTasks} />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic title="Completed" value={completedTasks} />
          </Card>
        </Col>
        <Col span={4}>
          <Card>
            <Statistic 
              title="Completion Rate" 
              value={completionRate} 
              suffix="%"
              precision={0}
            />
            <Progress percent={completionRate} size="small" style={{ marginTop: '8px' }} />
          </Card>
        </Col>
      </Row>

      {/* Action Buttons */}
      <div style={{ marginBottom: '16px' }}>
        <Button 
          type="primary" 
          icon={<PlusOutlined />} 
          onClick={handleCreateTask}
        >
          Create New Task
        </Button>
      </div>

      {/* Tasks Table */}
      <Card>
        <Table 
          columns={columns} 
          dataSource={tasks} 
          rowKey="id"
          pagination={{ pageSize: 10 }}
        />
      </Card>

      {/* Create/Edit Task Modal */}
      <Modal
        title={editingTask ? 'Edit Maintenance Task' : 'Create New Maintenance Task'}
        open={isModalVisible}
        onCancel={() => setIsModalVisible(false)}
        footer={null}
        width={800}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={onFinish}
          initialValues={{
            scheduleType: 'one_time',
            priority: 'medium',
            requiresApproval: false,
            notificationChannels: ['in_app']
          }}
        >
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="name"
                label="Task Name"
                rules={[{ required: true, message: 'Please enter a task name' }]}
              >
                <Input placeholder="Enter task name" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="type"
                label="Task Type"
                rules={[{ required: true, message: 'Please select a task type' }]}
              >
                <Select placeholder="Select task type">
                  <Option value="database_backup">Database Backup</Option>
                  <Option value="system_update">System Update</Option>
                  <Option value="cache_clear">Cache Clear</Option>
                  <Option value="log_rotation">Log Rotation</Option>
                  <Option value="custom">Custom</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>

          <Form.Item
            name="description"
            label="Description"
            rules={[{ required: true, message: 'Please enter a description' }]}
          >
            <Input.TextArea rows={3} placeholder="Enter task description" />
          </Form.Item>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="priority"
                label="Priority"
                rules={[{ required: true, message: 'Please select a priority' }]}
              >
                <Select placeholder="Select priority">
                  <Option value="low">Low</Option>
                  <Option value="medium">Medium</Option>
                  <Option value="high">High</Option>
                  <Option value="critical">Critical</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="scheduleType"
                label="Schedule Type"
                rules={[{ required: true, message: 'Please select a schedule type' }]}
              >
                <Select placeholder="Select schedule type">
                  <Option value="one_time">One-time</Option>
                  <Option value="recurring">Recurring</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>

          <Form.Item
            noStyle
            shouldUpdate={(prevValues, currentValues) => 
              prevValues.scheduleType !== currentValues.scheduleType
            }
          >
            {({ getFieldValue }) => {
              const scheduleType = getFieldValue('scheduleType');
              if (scheduleType === 'one_time') {
                return (
                  <Row gutter={16}>
                    <Col span={12}>
                      <Form.Item
                        name="scheduledTime"
                        label="Scheduled Date & Time"
                        rules={[{ required: true, message: 'Please select a date and time' }]}
                      >
                        <DatePicker showTime format="YYYY-MM-DD HH:mm" style={{ width: '100%' }} />
                      </Form.Item>
                    </Col>
                  </Row>
                );
              } else if (scheduleType === 'recurring') {
                return (
                  <>
                    <Row gutter={16}>
                      <Col span={12}>
                        <Form.Item
                          name={['recurrencePattern', 'frequency']}
                          label="Frequency"
                          rules={[{ required: true, message: 'Please select a frequency' }]}
                        >
                          <Select placeholder="Select frequency">
                            <Option value="daily">Daily</Option>
                            <Option value="weekly">Weekly</Option>
                            <Option value="monthly">Monthly</Option>
                            <Option value="yearly">Yearly</Option>
                          </Select>
                        </Form.Item>
                      </Col>
                      <Col span={12}>
                        <Form.Item
                          name={['recurrencePattern', 'interval']}
                          label="Interval"
                          rules={[{ required: true, message: 'Please enter an interval' }]}
                        >
                          <Input type="number" min={1} placeholder="Enter interval" />
                        </Form.Item>
                      </Col>
                    </Row>
                    <Form.Item
                      noStyle
                      shouldUpdate={(prevValues, currentValues) => 
                        prevValues.recurrencePattern?.frequency !== currentValues.recurrencePattern?.frequency
                      }
                    >
                      {({ getFieldValue }) => {
                        const frequency = getFieldValue(['recurrencePattern', 'frequency']);
                        if (frequency === 'weekly') {
                          return (
                            <Form.Item
                              name={['recurrencePattern', 'daysOfWeek']}
                              label="Days of Week"
                              rules={[{ required: true, message: 'Please select days' }]}
                            >
                              <Select mode="multiple" placeholder="Select days">
                                <Option value={0}>Sunday</Option>
                                <Option value={1}>Monday</Option>
                                <Option value={2}>Tuesday</Option>
                                <Option value={3}>Wednesday</Option>
                                <Option value={4}>Thursday</Option>
                                <Option value={5}>Friday</Option>
                                <Option value={6}>Saturday</Option>
                              </Select>
                            </Form.Item>
                          );
                        } else if (frequency === 'monthly') {
                          return (
                            <Form.Item
                              name={['recurrencePattern', 'dayOfMonth']}
                              label="Day of Month"
                              rules={[{ required: true, message: 'Please select a day' }]}
                            >
                              <Select placeholder="Select day">
                                {Array.from({ length: 31 }, (_, i) => i + 1).map(day => (
                                  <Option key={day} value={day}>{day}</Option>
                                ))}
                              </Select>
                            </Form.Item>
                          );
                        } else if (frequency === 'yearly') {
                          return (
                            <Row gutter={16}>
                              <Col span={12}>
                                <Form.Item
                                  name={['recurrencePattern', 'month']}
                                  label="Month"
                                  rules={[{ required: true, message: 'Please select a month' }]}
                                >
                                  <Select placeholder="Select month">
                                    {[
                                      'January', 'February', 'March', 'April', 'May', 'June',
                                      'July', 'August', 'September', 'October', 'November', 'December'
                                    ].map((month, index) => (
                                      <Option key={index} value={index + 1}>{month}</Option>
                                    ))}
                                  </Select>
                                </Form.Item>
                              </Col>
                              <Col span={12}>
                                <Form.Item
                                  name={['recurrencePattern', 'dayOfMonth']}
                                  label="Day of Month"
                                  rules={[{ required: true, message: 'Please select a day' }]}
                                >
                                  <Select placeholder="Select day">
                                    {Array.from({ length: 31 }, (_, i) => i + 1).map(day => (
                                      <Option key={day} value={day}>{day}</Option>
                                    ))}
                                  </Select>
                                </Form.Item>
                              </Col>
                            </Row>
                          );
                        }
                        return null;
                      }}
                    </Form.Item>
                  </>
                );
              }
              return null;
            }}
          </Form.Item>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="requiresApproval"
                label="Requires Approval"
                valuePropName="checked"
              >
                <Switch />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="notificationChannels"
                label="Notification Channels"
                rules={[{ required: true, message: 'Please select at least one channel' }]}
              >
                <Select mode="multiple" placeholder="Select notification channels">
                  <Option value="email">Email</Option>
                  <Option value="sms">SMS</Option>
                  <Option value="webhook">Webhook</Option>
                  <Option value="in_app">In-App</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit">
                {editingTask ? 'Update Task' : 'Create Task'}
              </Button>
              <Button onClick={() => setIsModalVisible(false)}>
                Cancel
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default MaintenanceScheduler;