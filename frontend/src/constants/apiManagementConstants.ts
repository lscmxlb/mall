/**
 * API Management Constants
 */

// API Status Constants
export const API_STATUS = {
  ACTIVE: 'active',
  INACTIVE: 'inactive',
  DEPRECATED: 'deprecated',
  MAINTENANCE: 'maintenance',
} as const;

// API Method Constants
export const API_METHODS = [
  'GET',
  'POST',
  'PUT',
  'PATCH',
  'DELETE',
  'HEAD',
  'OPTIONS',
] as const;

// API Authentication Types
export const AUTH_TYPES = {
  NONE: 'none',
  API_KEY: 'api_key',
  OAUTH2: 'oauth2',
  JWT: 'jwt',
  BASIC: 'basic',
} as const;

// API Rate Limit Units
export const RATE_LIMIT_UNITS = {
  SECOND: 'second',
  MINUTE: 'minute',
  HOUR: 'hour',
  DAY: 'day',
} as const;

// API Documentation Formats
export const DOC_FORMATS = {
  OPENAPI: 'openapi',
  SWAGGER: 'swagger',
  POSTMAN: 'postman',
  RAPIDOC: 'rapidoc',
} as const;

// Endpoint Monitoring Intervals
export const MONITORING_INTERVALS = {
  REALTIME: 'realtime',
  FIVE_MINUTES: '5m',
  FIFTEEN_MINUTES: '15m',
  THIRTY_MINUTES: '30m',
  ONE_HOUR: '1h',
  SIX_HOURS: '6h',
  TWELVE_HOURS: '12h',
  DAILY: 'daily',
} as const;

// System Health Metrics
export const HEALTH_METRICS = {
  CPU_USAGE: 'cpu_usage',
  MEMORY_USAGE: 'memory_usage',
  DISK_USAGE: 'disk_usage',
  NETWORK_TRAFFIC: 'network_traffic',
  DATABASE_CONNECTIONS: 'database_connections',
  CACHE_HIT_RATIO: 'cache_hit_ratio',
  RESPONSE_TIME: 'response_time',
  ERROR_RATE: 'error_rate',
  REQUEST_RATE: 'request_rate',
} as const;

// Maintenance Task Types
export const MAINTENANCE_TASK_TYPES = {
  DATABASE_OPTIMIZATION: 'database_optimization',
  CACHE_CLEANUP: 'cache_cleanup',
  LOG_ROTATION: 'log_rotation',
  BACKUP: 'backup',
  SECURITY_SCAN: 'security_scan',
  PERFORMANCE_TUNING: 'performance_tuning',
  INDEX_REBUILD: 'index_rebuild',
  DATA_VALIDATION: 'data_validation',
} as const;

// Maintenance Task Priorities
export const MAINTENANCE_PRIORITIES = {
  LOW: 'low',
  MEDIUM: 'medium',
  HIGH: 'high',
  CRITICAL: 'critical',
} as const;

// Maintenance Task Statuses
export const MAINTENANCE_STATUSES = {
  PENDING: 'pending',
  SCHEDULED: 'scheduled',
  RUNNING: 'running',
  COMPLETED: 'completed',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
} as const;

// Alert Notification Channels
export const NOTIFICATION_CHANNELS = {
  EMAIL: 'email',
  SMS: 'sms',
  SLACK: 'slack',
  WEBHOOK: 'webhook',
  IN_APP: 'in_app',
} as const;

// Alert Severity Levels
export const ALERT_SEVERITIES = {
  INFO: 'info',
  WARNING: 'warning',
  ERROR: 'error',
  CRITICAL: 'critical',
} as const;

// API Dashboard Chart Types
export const DASHBOARD_CHART_TYPES = {
  LINE: 'line',
  BAR: 'bar',
  PIE: 'pie',
  AREA: 'area',
  SCATTER: 'scatter',
  HEATMAP: 'heatmap',
} as const;

// Default Pagination Settings
export const DEFAULT_PAGINATION = {
  PAGE_SIZE: 20,
  PAGE_SIZES: [10, 20, 50, 100],
} as const;

// Default Date Range Options
export const DATE_RANGE_OPTIONS = {
  LAST_24_HOURS: 'last_24_hours',
  LAST_7_DAYS: 'last_7_days',
  LAST_30_DAYS: 'last_30_days',
  LAST_90_DAYS: 'last_90_days',
  CUSTOM: 'custom',
} as const;

// API Response Time Thresholds (in milliseconds)
export const RESPONSE_TIME_THRESHOLDS = {
  EXCELLENT: 100,
  GOOD: 300,
  FAIR: 500,
  POOR: 1000,
  CRITICAL: 2000,
} as const;

// Error Rate Thresholds (percentage)
export const ERROR_RATE_THRESHOLDS = {
  GOOD: 1,
  WARNING: 5,
  CRITICAL: 10,
} as const;