export interface SystemHealthMetrics {
  cpuUsage: number;
  memoryUsage: number;
  diskUsage: number;
  networkIn: number;
  networkOut: number;
  responseTime: number;
  uptime: number;
  timestamp: string;
}

export interface ServiceStatus {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy';
  lastChecked: string;
  details?: Record<string, any>;
}

export interface AlertConfig {
  id: string;
  name: string;
  metric: string;
  threshold: number;
  operator: '>' | '<' | '>=' | '<=' | '==';
  duration: number; // in seconds
  severity: 'info' | 'warning' | 'critical';
  enabled: boolean;
  notificationChannels: string[];
}

export interface MaintenanceTask {
  id: string;
  title: string;
  description: string;
  type: 'system' | 'database' | 'security' | 'performance' | 'other';
  priority: 'low' | 'medium' | 'high' | 'critical';
  status: 'pending' | 'scheduled' | 'in-progress' | 'completed' | 'cancelled';
  scheduledTime?: string;
  startTime?: string;
  endTime?: string;
  duration?: number; // in minutes
  assignee?: string;
  approver?: string;
  approvalStatus?: 'pending' | 'approved' | 'rejected';
  approvalComments?: string;
  logs?: string[];
  results?: Record<string, any>;
}

export interface MaintenanceSchedule {
  id: string;
  taskId: string;
  cronExpression: string;
  timezone: string;
  nextRun: string;
  lastRun?: string;
  enabled: boolean;
}

export interface SystemLogEntry {
  id: string;
  timestamp: string;
  level: 'debug' | 'info' | 'warning' | 'error' | 'critical';
  source: string;
  message: string;
  details?: Record<string, any>;
}

export interface NotificationChannel {
  id: string;
  name: string;
  type: 'email' | 'sms' | 'webhook' | 'slack' | 'teams' | 'pagerduty';
  config: Record<string, any>;
  enabled: boolean;
}

export interface APIEndpoint {
  id: string;
  path: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH' | 'HEAD' | 'OPTIONS';
  name: string;
  description: string;
  status: 'active' | 'deprecated' | 'disabled';
  version: string;
  tags: string[];
  rateLimit?: {
    requests: number;
    window: number; // in seconds
  };
  authentication?: {
    required: boolean;
    type: 'api-key' | 'oauth2' | 'jwt' | 'basic';
  };
}

export interface APIAccessLog {
  id: string;
  endpointId: string;
  timestamp: string;
  clientId: string;
  userId?: string;
  statusCode: number;
  responseTime: number;
  ip: string;
  userAgent: string;
  requestBodySize?: number;
  responseBodySize?: number;
}

export interface APIPerformanceMetrics {
  endpointId: string;
  period: 'hourly' | 'daily' | 'weekly' | 'monthly';
  data: {
    timestamp: string;
    avgResponseTime: number;
    p95ResponseTime: number;
    p99ResponseTime: number;
    requestCount: number;
    errorRate: number;
    bandwidth: number;
  }[];
}