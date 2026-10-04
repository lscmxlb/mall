// Mock data for system monitoring components

import { 
  SystemHealthMetrics, 
  ServerStatus, 
  DatabaseMetrics, 
  CacheMetrics, 
  NetworkMetrics, 
  ResourceUsage, 
  HealthCheckResult,
  AlertConfiguration,
  AlertHistoryItem
} from '../types/systemMonitoring';

// Current system health metrics
export const mockSystemHealthMetrics: SystemHealthMetrics = {
  timestamp: new Date().toISOString(),
  uptime: 1209600, // 14 days in seconds
  cpuUsage: 45.7,
  memoryUsage: 68.2,
  diskUsage: 72.5,
  loadAverage: [1.2, 1.5, 1.8],
  activeProcesses: 245,
  networkTraffic: {
    incoming: 1250000, // bytes per second
    outgoing: 850000,
    total: 2100000
  },
  responseTime: 125, // ms
  errorRate: 0.02, // 2%
  requestRate: 150 // requests per second
};

// Server status information
export const mockServerStatus: ServerStatus[] = [
  {
    id: 'server-1',
    name: 'Web Server 1',
    status: 'healthy',
    ipAddress: '192.168.1.10',
    location: 'Primary Data Center',
    lastChecked: new Date(Date.now() - 30000).toISOString(), // 30 seconds ago
    cpuUsage: 42.3,
    memoryUsage: 65.8,
    diskUsage: 70.2,
    uptime: 1209600,
    services: [
      { name: 'nginx', status: 'running', pid: 1234 },
      { name: 'gunicorn', status: 'running', pid: 1235 },
      { name: 'redis', status: 'running', pid: 1236 }
    ]
  },
  {
    id: 'server-2',
    name: 'Web Server 2',
    status: 'healthy',
    ipAddress: '192.168.1.11',
    location: 'Primary Data Center',
    lastChecked: new Date(Date.now() - 35000).toISOString(), // 35 seconds ago
    cpuUsage: 38.7,
    memoryUsage: 62.1,
    diskUsage: 68.9,
    uptime: 1209500,
    services: [
      { name: 'nginx', status: 'running', pid: 1234 },
      { name: 'gunicorn', status: 'running', pid: 1235 },
      { name: 'redis', status: 'running', pid: 1236 }
    ]
  },
  {
    id: 'server-3',
    name: 'Database Server',
    status: 'warning',
    ipAddress: '192.168.1.20',
    location: 'Primary Data Center',
    lastChecked: new Date(Date.now() - 25000).toISOString(), // 25 seconds ago
    cpuUsage: 78.2,
    memoryUsage: 85.3,
    diskUsage: 82.7,
    uptime: 1209700,
    services: [
      { name: 'postgresql', status: 'running', pid: 2345 },
      { name: 'pgbouncer', status: 'running', pid: 2346 }
    ]
  },
  {
    id: 'server-4',
    name: 'Cache Server',
    status: 'healthy',
    ipAddress: '192.168.1.30',
    location: 'Primary Data Center',
    lastChecked: new Date(Date.now() - 40000).toISOString(), // 40 seconds ago
    cpuUsage: 25.4,
    memoryUsage: 45.6,
    diskUsage: 35.2,
    uptime: 1209800,
    services: [
      { name: 'redis', status: 'running', pid: 3456 },
      { name: 'memcached', status: 'running', pid: 3457 }
    ]
  }
];

// Database metrics
export const mockDatabaseMetrics: DatabaseMetrics = {
  connections: 125,
  activeQueries: 45,
  idleConnections: 80,
  cacheHitRatio: 92.5,
  slowQueries: 3,
  replicationLag: 0.05, // seconds
  tableSize: 1250000000, // bytes
  indexSize: 350000000,
  deadlocks: 0,
  transactionsPerSecond: 85,
  averageQueryTime: 15.2, // ms
  longestRunningQuery: 1250 // ms
};

// Cache metrics
export const mockCacheMetrics: CacheMetrics = {
  hits: 125000,
  misses: 8500,
  hitRatio: 93.6,
  evictions: 1250,
  usedMemory: 1250000000, // bytes
  maxMemory: 2000000000,
  keys: 250000,
  averageGetTime: 0.8, // ms
  averageSetTime: 1.2, // ms
  expiredKeys: 5000
};

// Network metrics
export const mockNetworkMetrics: NetworkMetrics = {
  bandwidth: {
    incoming: 12500000, // bytes per second
    outgoing: 8500000,
    total: 21000000
  },
  packets: {
    received: 12500,
    sent: 8500,
    dropped: 125
  },
  latency: {
    min: 0.5, // ms
    max: 15.2,
    avg: 2.8
  },
  errors: {
    receive: 5,
    send: 3
  },
  connections: {
    established: 1250,
    waiting: 45,
    closed: 8500
  }
};

// Resource usage history (last 24 hours)
export const mockResourceUsageHistory: ResourceUsage[] = Array.from({ length: 24 }, (_, i) => {
  const timestamp = new Date(Date.now() - (23 - i) * 3600000).toISOString();
  return {
    timestamp,
    cpuUsage: Math.random() * 30 + 40, // 40-70%
    memoryUsage: Math.random() * 20 + 60, // 60-80%
    diskUsage: Math.random() * 10 + 70, // 70-80%
    networkTraffic: Math.random() * 1000000 + 1000000, // 1-2 MB/s
    responseTime: Math.random() * 50 + 100, // 100-150ms
    errorRate: Math.random() * 0.03, // 0-3%
    requestRate: Math.random() * 50 + 100 // 100-150 req/s
  };
});

// Health check results
export const mockHealthCheckResults: HealthCheckResult[] = [
  {
    id: 'check-1',
    name: 'Database Connection',
    status: 'pass',
    duration: 15, // ms
    timestamp: new Date(Date.now() - 60000).toISOString(),
    details: {
      host: 'db.example.com',
      port: 5432,
      database: 'production'
    }
  },
  {
    id: 'check-2',
    name: 'Cache Service',
    status: 'pass',
    duration: 8, // ms
    timestamp: new Date(Date.now() - 60000).toISOString(),
    details: {
      host: 'cache.example.com',
      port: 6379,
      database: 0
    }
  },
  {
    id: 'check-3',
    name: 'External API',
    status: 'warn',
    duration: 1250, // ms
    timestamp: new Date(Date.now() - 60000).toISOString(),
    details: {
      url: 'https://api.external.com/health',
      statusCode: 200,
      responseTime: 1250
    }
  },
  {
    id: 'check-4',
    name: 'File System',
    status: 'pass',
    duration: 25, // ms
    timestamp: new Date(Date.now() - 60000).toISOString(),
    details: {
      path: '/var/www',
      availableSpace: 50000000000 // 50GB
    }
  },
  {
    id: 'check-5',
    name: 'Message Queue',
    status: 'pass',
    duration: 12, // ms
    timestamp: new Date(Date.now() - 60000).toISOString(),
    details: {
      host: 'queue.example.com',
      port: 5672,
      queueCount: 125
    }
  }
];

// Alert configurations
export const mockAlertConfigurations: AlertConfiguration[] = [
  {
    id: 'alert-1',
    name: 'High CPU Usage',
    enabled: true,
    severity: 'warning',
    condition: 'cpuUsage > 80',
    threshold: 80,
    duration: 300, // 5 minutes
    notificationChannels: ['email', 'slack'],
    recipients: ['admin@example.com', '#alerts']
  },
  {
    id: 'alert-2',
    name: 'High Memory Usage',
    enabled: true,
    severity: 'critical',
    condition: 'memoryUsage > 90',
    threshold: 90,
    duration: 600, // 10 minutes
    notificationChannels: ['email', 'slack', 'sms'],
    recipients: ['admin@example.com', '#alerts', '+1234567890']
  },
  {
    id: 'alert-3',
    name: 'High Error Rate',
    enabled: true,
    severity: 'critical',
    condition: 'errorRate > 5',
    threshold: 5,
    duration: 300, // 5 minutes
    notificationChannels: ['email', 'slack'],
    recipients: ['dev-team@example.com', '#alerts']
  },
  {
    id: 'alert-4',
    name: 'Slow Response Time',
    enabled: true,
    severity: 'warning',
    condition: 'responseTime > 1000',
    threshold: 1000,
    duration: 600, // 10 minutes
    notificationChannels: ['email'],
    recipients: ['dev-team@example.com']
  },
  {
    id: 'alert-5',
    name: 'Database Connection Issues',
    enabled: true,
    severity: 'critical',
    condition: 'databaseConnections < 10',
    threshold: 10,
    duration: 60, // 1 minute
    notificationChannels: ['email', 'slack', 'sms'],
    recipients: ['dba@example.com', '#alerts', '+1234567890']
  }
];

// Alert history
export const mockAlertHistory: AlertHistoryItem[] = [
  {
    id: 'history-1',
    alertId: 'alert-1',
    alertName: 'High CPU Usage',
    triggeredAt: new Date(Date.now() - 3600000).toISOString(), // 1 hour ago
    resolvedAt: new Date(Date.now() - 1800000).toISOString(), // 30 minutes ago
    severity: 'warning',
    message: 'CPU usage exceeded 80% threshold for more than 5 minutes',
    affectedSystems: ['server-3'],
    acknowledgedBy: 'john.doe',
    resolutionNotes: 'Identified and terminated resource-intensive process'
  },
  {
    id: 'history-2',
    alertId: 'alert-3',
    alertName: 'High Error Rate',
    triggeredAt: new Date(Date.now() - 7200000).toISOString(), // 2 hours ago
    resolvedAt: new Date(Date.now() - 6600000).toISOString(), // 1 hour 50 minutes ago
    severity: 'critical',
    message: 'Error rate exceeded 5% threshold for more than 5 minutes',
    affectedSystems: ['server-1', 'server-2'],
    acknowledgedBy: 'jane.smith',
    resolutionNotes: 'Fixed bug in authentication service causing 500 errors'
  },
  {
    id: 'history-3',
    alertId: 'alert-2',
    alertName: 'High Memory Usage',
    triggeredAt: new Date(Date.now() - 86400000).toISOString(), // 24 hours ago
    resolvedAt: new Date(Date.now() - 82800000).toISOString(), // 23 hours ago
    severity: 'critical',
    message: 'Memory usage exceeded 90% threshold for more than 10 minutes',
    affectedSystems: ['server-3'],
    acknowledgedBy: 'admin',
    resolutionNotes: 'Restarted database service to clear memory leak'
  },
  {
    id: 'history-4',
    alertId: 'alert-4',
    alertName: 'Slow Response Time',
    triggeredAt: new Date(Date.now() - 172800000).toISOString(), // 48 hours ago
    resolvedAt: new Date(Date.now() - 171000000).toISOString(), // 47.5 hours ago
    severity: 'warning',
    message: 'Response time exceeded 1000ms threshold for more than 10 minutes',
    affectedSystems: ['server-1', 'server-2'],
    acknowledgedBy: 'dev-team',
    resolutionNotes: 'Optimized database queries causing slow responses'
  },
  {
    id: 'history-5',
    alertId: 'alert-5',
    alertName: 'Database Connection Issues',
    triggeredAt: new Date(Date.now() - 259200000).toISOString(), // 72 hours ago
    resolvedAt: new Date(Date.now() - 258600000).toISOString(), // 71.8 hours ago
    severity: 'critical',
    message: 'Database connections dropped below 10 for more than 1 minute',
    affectedSystems: ['server-3'],
    acknowledgedBy: 'dba-team',
    resolutionNotes: 'Increased connection pool size and fixed connection leak'
  }
];