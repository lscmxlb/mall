/**
 * System Monitoring Constants
 * 
 * This file contains all constants related to system monitoring functionality.
 */

// Health status indicators
export const HEALTH_STATUS = {
  CRITICAL: 'critical',
  WARNING: 'warning',
  HEALTHY: 'healthy',
  UNKNOWN: 'unknown'
} as const;

// Metric types
export const METRIC_TYPES = {
  CPU: 'cpu',
  MEMORY: 'memory',
  DISK: 'disk',
  NETWORK: 'network',
  DATABASE: 'database',
  CACHE: 'cache',
  API: 'api',
  CUSTOM: 'custom'
} as const;

// Time ranges for monitoring data
export const TIME_RANGES = {
  LAST_15_MINUTES: '15m',
  LAST_30_MINUTES: '30m',
  LAST_HOUR: '1h',
  LAST_3_HOURS: '3h',
  LAST_6_HOURS: '6h',
  LAST_12_HOURS: '12h',
  LAST_24_HOURS: '24h',
  LAST_7_DAYS: '7d',
  LAST_30_DAYS: '30d'
} as const;

// Alert severity levels
export const ALERT_SEVERITY = {
  CRITICAL: 'critical',
  HIGH: 'high',
  MEDIUM: 'medium',
  LOW: 'low',
  INFO: 'info'
} as const;

// Alert statuses
export const ALERT_STATUS = {
  ACTIVE: 'active',
  ACKNOWLEDGED: 'acknowledged',
  RESOLVED: 'resolved',
  SILENCED: 'silenced'
} as const;

// System component types
export const COMPONENT_TYPES = {
  SERVER: 'server',
  DATABASE: 'database',
  CACHE: 'cache',
  MESSAGE_QUEUE: 'message_queue',
  EXTERNAL_SERVICE: 'external_service',
  MICROSERVICE: 'microservice',
  CONTAINER: 'container',
  POD: 'pod',
  NODE: 'node'
} as const;

// Default thresholds for system metrics
export const DEFAULT_THRESHOLDS = {
  CPU_USAGE: 80, // Percentage
  MEMORY_USAGE: 85, // Percentage
  DISK_USAGE: 90, // Percentage
  NETWORK_LATENCY: 200, // Milliseconds
  DATABASE_CONNECTIONS: 80, // Percentage of max connections
  CACHE_HIT_RATIO: 70, // Percentage
  API_RESPONSE_TIME: 1000, // Milliseconds
  API_ERROR_RATE: 5 // Percentage
} as const;

// Refresh intervals for monitoring data (in milliseconds)
export const REFRESH_INTERVALS = {
  REAL_TIME: 5000, // 5 seconds
  FAST: 10000, // 10 seconds
  NORMAL: 30000, // 30 seconds
  SLOW: 60000, // 1 minute
  MANUAL: 0 // No auto-refresh
} as const;

// Chart types for visualization
export const CHART_TYPES = {
  LINE: 'line',
  AREA: 'area',
  BAR: 'bar',
  PIE: 'pie',
  GAUGE: 'gauge',
  HEATMAP: 'heatmap',
  TABLE: 'table'
} as const;

// Default chart configurations
export const DEFAULT_CHART_CONFIG = {
  height: 300,
  width: '100%',
  animation: true,
  tooltip: true,
  legend: true,
  grid: true,
  zoom: true
};

// Notification channels
export const NOTIFICATION_CHANNELS = {
  EMAIL: 'email',
  SMS: 'sms',
  SLACK: 'slack',
  DISCORD: 'discord',
  WEBHOOK: 'webhook',
  IN_APP: 'in_app',
  PUSH: 'push'
} as const;

// Maintenance window types
export const MAINTENANCE_WINDOW_TYPES = {
  DAILY: 'daily',
  WEEKLY: 'weekly',
  MONTHLY: 'monthly',
  CUSTOM: 'custom'
} as const;

// System health check endpoints
export const HEALTH_CHECK_ENDPOINTS = {
  LIVENESS: '/health/liveness',
  READINESS: '/health/readiness',
  STARTUP: '/health/startup'
} as const;

// Default polling configuration
export const POLLING_CONFIG = {
  defaultInterval: 30000, // 30 seconds
  minInterval: 1000, // 1 second
  maxInterval: 300000, // 5 minutes
  backoffMultiplier: 1.5,
  maxRetries: 3
} as const;