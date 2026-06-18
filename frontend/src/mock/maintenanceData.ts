// Mock data for maintenance tasks
export const mockMaintenanceTasks = [
  {
    id: '1',
    title: 'Database Optimization',
    description: 'Optimize database indexes and clean up old records',
    status: 'scheduled',
    priority: 'high',
    scheduledTime: '2026-03-15T02:00:00Z',
    durationEstimate: 120, // minutes
    assignedTo: 'system',
    category: 'database',
    recurrence: 'weekly',
    recurrencePattern: 'sunday',
    lastExecuted: null,
    nextExecution: '2026-03-15T02:00:00Z',
    notifications: [
      {
        type: 'email',
        recipients: ['admin@example.com'],
        timing: 'before',
        offset: 3600 // 1 hour before
      }
    ],
    approvalRequired: true,
    approvalStatus: 'pending',
    approvalWorkflowId: 'wf-db-maintenance',
    logs: []
  },
  {
    id: '2',
    title: 'Cache Cleanup',
    description: 'Clear expired cache entries and optimize memory usage',
    status: 'completed',
    priority: 'medium',
    scheduledTime: '2026-03-10T01:00:00Z',
    durationEstimate: 30,
    actualDuration: 28,
    assignedTo: 'system',
    category: 'cache',
    recurrence: 'daily',
    lastExecuted: '2026-03-10T01:00:00Z',
    nextExecution: '2026-03-11T01:00:00Z',
    notifications: [],
    approvalRequired: false,
    logs: [
      {
        timestamp: '2026-03-10T01:00:05Z',
        level: 'info',
        message: 'Starting cache cleanup'
      },
      {
        timestamp: '2026-03-10T01:28:12Z',
        level: 'info',
        message: 'Cache cleanup completed successfully'
      }
    ]
  },
  {
    id: '3',
    title: 'Security Patch Installation',
    description: 'Install latest security patches for the application',
    status: 'in-progress',
    priority: 'critical',
    scheduledTime: '2026-03-11T08:00:00Z',
    durationEstimate: 60,
    assignedTo: 'admin',
    category: 'security',
    recurrence: 'none',
    lastExecuted: null,
    nextExecution: null,
    notifications: [
      {
        type: 'email',
        recipients: ['admin@example.com', 'security@example.com'],
        timing: 'during',
        offset: 0
      },
      {
        type: 'slack',
        channel: '#system-alerts',
        timing: 'during',
        offset: 0
      }
    ],
    approvalRequired: true,
    approvalStatus: 'approved',
    approvalWorkflowId: 'wf-security-patch',
    logs: [
      {
        timestamp: '2026-03-11T08:00:00Z',
        level: 'info',
        message: 'Starting security patch installation'
      },
      {
        timestamp: '2026-03-11T08:05:23Z',
        level: 'info',
        message: 'Downloading patches...'
      }
    ]
  },
  {
    id: '4',
    title: 'Log Rotation',
    description: 'Rotate and archive system logs',
    status: 'scheduled',
    priority: 'low',
    scheduledTime: '2026-03-12T00:00:00Z',
    durationEstimate: 15,
    assignedTo: 'system',
    category: 'logging',
    recurrence: 'monthly',
    recurrencePattern: 'first-day',
    lastExecuted: '2026-02-12T00:00:00Z',
    nextExecution: '2026-03-12T00:00:00Z',
    notifications: [],
    approvalRequired: false,
    logs: []
  },
  {
    id: '5',
    title: 'API Performance Analysis',
    description: 'Analyze API performance metrics and generate report',
    status: 'failed',
    priority: 'medium',
    scheduledTime: '2026-03-09T12:00:00Z',
    durationEstimate: 45,
    actualDuration: 10,
    assignedTo: 'system',
    category: 'monitoring',
    recurrence: 'weekly',
    recurrencePattern: 'saturday',
    lastExecuted: '2026-03-09T12:00:00Z',
    nextExecution: '2026-03-16T12:00:00Z',
    notifications: [
      {
        type: 'email',
        recipients: ['admin@example.com'],
        timing: 'after',
        offset: 0
      }
    ],
    approvalRequired: false,
    logs: [
      {
        timestamp: '2026-03-09T12:00:00Z',
        level: 'info',
        message: 'Starting API performance analysis'
      },
      {
        timestamp: '2026-03-09T12:10:15Z',
        level: 'error',
        message: 'Failed to connect to monitoring service'
      }
    ],
    error: 'Connection timeout to monitoring service'
  }
];

export const mockMaintenanceCategories = [
  { id: 'database', name: 'Database', icon: 'database' },
  { id: 'cache', name: 'Cache', icon: 'memory' },
  { id: 'security', name: 'Security', icon: 'security' },
  { id: 'logging', name: 'Logging', icon: 'description' },
  { id: 'monitoring', name: 'Monitoring', icon: 'monitoring' },
  { id: 'backup', name: 'Backup', icon: 'backup' },
  { id: 'network', name: 'Network', icon: 'network' },
  { id: 'storage', name: 'Storage', icon: 'storage' }
];

export const mockMaintenancePriorities = [
  { value: 'low', label: 'Low', color: '#52c41a' },
  { value: 'medium', label: 'Medium', color: '#faad14' },
  { value: 'high', label: 'High', color: '#f5222d' },
  { value: 'critical', label: 'Critical', color: '#eb2f96' }
];

export const mockMaintenanceStatuses = [
  { value: 'scheduled', label: 'Scheduled', color: '#1890ff' },
  { value: 'in-progress', label: 'In Progress', color: '#722ed1' },
  { value: 'completed', label: 'Completed', color: '#52c41a' },
  { value: 'failed', label: 'Failed', color: '#f5222d' },
  { value: 'cancelled', label: 'Cancelled', color: '#bfbfbf' }
];

export const mockRecurrenceOptions = [
  { value: 'none', label: 'None' },
  { value: 'daily', label: 'Daily' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'monthly', label: 'Monthly' },
  { value: 'yearly', label: 'Yearly' }
];

export const mockWeeklyRecurrencePatterns = [
  { value: 'monday', label: 'Monday' },
  { value: 'tuesday', label: 'Tuesday' },
  { value: 'wednesday', label: 'Wednesday' },
  { value: 'thursday', label: 'Thursday' },
  { value: 'friday', label: 'Friday' },
  { value: 'saturday', label: 'Saturday' },
  { value: 'sunday', label: 'Sunday' }
];

export const mockMonthlyRecurrencePatterns = [
  { value: 'first-day', label: 'First day of month' },
  { value: 'last-day', label: 'Last day of month' },
  { value: '15th', label: '15th of month' }
];

export const mockNotificationTypes = [
  { value: 'email', label: 'Email', icon: 'mail' },
  { value: 'slack', label: 'Slack', icon: 'message' },
  { value: 'sms', label: 'SMS', icon: 'phone' },
  { value: 'webhook', label: 'Webhook', icon: 'link' }
];

export const mockNotificationTimings = [
  { value: 'before', label: 'Before execution', offsetOptions: [3600, 7200, 14400, 86400] }, // 1h, 2h, 4h, 24h
  { value: 'during', label: 'During execution', offsetOptions: [0] },
  { value: 'after', label: 'After execution', offsetOptions: [0, 3600, 7200] } // immediate, 1h, 2h
];