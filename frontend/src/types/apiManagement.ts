export interface APIEndpoint {
  id: string;
  name: string;
  path: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  description: string;
  status: 'active' | 'inactive' | 'deprecated';
  responseTime: number;
  errorRate: number;
  lastAccessed: string;
  tags: string[];
}

export interface APISpec {
  id: string;
  name: string;
  version: string;
  description: string;
  endpoints: APIEndpoint[];
  lastUpdated: string;
  owner: string;
  status: 'draft' | 'published' | 'archived';
}

export interface APIAccessLog {
  id: string;
  endpointId: string;
  timestamp: string;
  responseTime: number;
  statusCode: number;
  userId: string;
  ipAddress: string;
  userAgent: string;
}

export interface SystemHealthMetric {
  id: string;
  name: string;
  value: number;
  unit: string;
  threshold: {
    warning: number;
    critical: number;
  };
  status: 'healthy' | 'warning' | 'critical';
  lastUpdated: string;
}

export interface SystemHealthStatus {
  overallStatus: 'healthy' | 'degraded' | 'critical';
  metrics: SystemHealthMetric[];
  lastUpdated: string;
}

export interface MaintenanceTask {
  id: string;
  title: string;
  description: string;
  schedule: {
    type: 'one-time' | 'recurring';
    startTime: string;
    endTime?: string;
    recurrence?: 'daily' | 'weekly' | 'monthly';
  };
  status: 'pending' | 'in-progress' | 'completed' | 'cancelled';
  priority: 'low' | 'medium' | 'high' | 'critical';
  assignedTo: string[];
  createdAt: string;
  updatedAt: string;
  workflowId?: string;
}

export interface AlertNotification {
  id: string;
  title: string;
  message: string;
  severity: 'info' | 'warning' | 'error' | 'critical';
  source: string;
  timestamp: string;
  acknowledged: boolean;
  acknowledgedBy?: string;
  acknowledgedAt?: string;
}

export interface APIPerformanceData {
  endpointId: string;
  timestamp: string;
  responseTime: number;
  throughput: number;
  errorRate: number;
  cpuUsage: number;
  memoryUsage: number;
}

export interface APIStatistics {
  totalRequests: number;
  averageResponseTime: number;
  errorRate: number;
  topEndpoints: APIEndpoint[];
  usageByDay: {
    date: string;
    count: number;
  }[];
}