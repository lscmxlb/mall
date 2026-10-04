/**
 * Maintenance Constants
 * 
 * This file contains all constants related to maintenance operations
 * in the system.
 */

// Maintenance task priorities
export const MAINTENANCE_PRIORITIES = {
  CRITICAL: 'critical',
  HIGH: 'high',
  MEDIUM: 'medium',
  LOW: 'low'
} as const;

export type MaintenancePriority = typeof MAINTENANCE_PRIORITIES[keyof typeof MAINTENANCE_PRIORITIES];

// Maintenance task statuses
export const MAINTENANCE_STATUSES = {
  PENDING: 'pending',
  APPROVED: 'approved',
  IN_PROGRESS: 'in_progress',
  COMPLETED: 'completed',
  CANCELLED: 'cancelled',
  FAILED: 'failed'
} as const;

export type MaintenanceStatus = typeof MAINTENANCE_STATUSES[keyof typeof MAINTENANCE_STATUSES];

// Maintenance task types
export const MAINTENANCE_TYPES = {
  DATABASE_OPTIMIZATION: 'database_optimization',
  CACHE_CLEARING: 'cache_clearing',
  INDEX_REBUILDING: 'index_rebuilding',
  LOG_ROTATION: 'log_rotation',
  SECURITY_SCAN: 'security_scan',
  BACKUP: 'backup',
  SYSTEM_UPDATE: 'system_update',
  CUSTOM: 'custom'
} as const;

export type MaintenanceType = typeof MAINTENANCE_TYPES[keyof typeof MAINTENANCE_TYPES];

// Maintenance recurrence patterns
export const MAINTENANCE_RECURRENCE_PATTERNS = {
  NONE: 'none',
  DAILY: 'daily',
  WEEKLY: 'weekly',
  MONTHLY: 'monthly',
  QUARTERLY: 'quarterly',
  YEARLY: 'yearly'
} as const;

export type MaintenanceRecurrencePattern = typeof MAINTENANCE_RECURRENCE_PATTERNS[keyof typeof MAINTENANCE_RECURRENCE_PATTERNS];

// Maintenance execution windows
export const MAINTENANCE_EXECUTION_WINDOWS = {
  OFF_PEAK: 'off_peak',
  NIGHTLY: 'nightly',
  WEEKEND: 'weekend',
  CUSTOM: 'custom'
} as const;

export type MaintenanceExecutionWindow = typeof MAINTENANCE_EXECUTION_WINDOWS[keyof typeof MAINTENANCE_EXECUTION_WINDOWS];

// Maintenance notification settings
export const MAINTENANCE_NOTIFICATION_SETTINGS = {
  BEFORE_START: 'before_start',
  ON_COMPLETION: 'on_completion',
  ON_FAILURE: 'on_failure',
  ALL: 'all'
} as const;

export type MaintenanceNotificationSetting = typeof MAINTENANCE_NOTIFICATION_SETTINGS[keyof typeof MAINTENANCE_NOTIFICATION_SETTINGS];

// Default maintenance task durations (in minutes)
export const DEFAULT_MAINTENANCE_DURATIONS = {
  [MAINTENANCE_TYPES.DATABASE_OPTIMIZATION]: 60,
  [MAINTENANCE_TYPES.CACHE_CLEARING]: 15,
  [MAINTENANCE_TYPES.INDEX_REBUILDING]: 120,
  [MAINTENANCE_TYPES.LOG_ROTATION]: 30,
  [MAINTENANCE_TYPES.SECURITY_SCAN]: 90,
  [MAINTENANCE_TYPES.BACKUP]: 180,
  [MAINTENANCE_TYPES.SYSTEM_UPDATE]: 120,
  [MAINTENANCE_TYPES.CUSTOM]: 60
} as const;

// Maintenance impact levels
export const MAINTENANCE_IMPACT_LEVELS = {
  NONE: 'none',
  LOW: 'low',
  MEDIUM: 'medium',
  HIGH: 'high',
  CRITICAL: 'critical'
} as const;

export type MaintenanceImpactLevel = typeof MAINTENANCE_IMPACT_LEVELS[keyof typeof MAINTENANCE_IMPACT_LEVELS];

// Maintenance approval requirements
export const MAINTENANCE_APPROVAL_REQUIREMENTS = {
  [MAINTENANCE_IMPACT_LEVELS.NONE]: false,
  [MAINTENANCE_IMPACT_LEVELS.LOW]: false,
  [MAINTENANCE_IMPACT_LEVELS.MEDIUM]: true,
  [MAINTENANCE_IMPACT_LEVELS.HIGH]: true,
  [MAINTENANCE_IMPACT_LEVELS.CRITICAL]: true
} as const;

// Maintenance resource requirements
export const MAINTENANCE_RESOURCE_REQUIREMENTS = {
  [MAINTENANCE_TYPES.DATABASE_OPTIMIZATION]: {
    cpu: 'medium',
    memory: 'high',
    disk: 'medium',
    network: 'low'
  },
  [MAINTENANCE_TYPES.CACHE_CLEARING]: {
    cpu: 'low',
    memory: 'low',
    disk: 'low',
    network: 'low'
  },
  [MAINTENANCE_TYPES.INDEX_REBUILDING]: {
    cpu: 'high',
    memory: 'high',
    disk: 'high',
    network: 'low'
  },
  [MAINTENANCE_TYPES.LOG_ROTATION]: {
    cpu: 'low',
    memory: 'low',
    disk: 'medium',
    network: 'low'
  },
  [MAINTENANCE_TYPES.SECURITY_SCAN]: {
    cpu: 'medium',
    memory: 'medium',
    disk: 'low',
    network: 'high'
  },
  [MAINTENANCE_TYPES.BACKUP]: {
    cpu: 'medium',
    memory: 'medium',
    disk: 'high',
    network: 'high'
  },
  [MAINTENANCE_TYPES.SYSTEM_UPDATE]: {
    cpu: 'medium',
    memory: 'medium',
    disk: 'medium',
    network: 'medium'
  },
  [MAINTENANCE_TYPES.CUSTOM]: {
    cpu: 'medium',
    memory: 'medium',
    disk: 'medium',
    network: 'medium'
  }
} as const;

// Maintenance scheduling constraints
export const MAINTENANCE_SCHEDULING_CONSTRAINTS = {
  MIN_INTERVAL_MINUTES: 15,
  MAX_DURATION_HOURS: 24,
  MAX_CONCURRENT_TASKS: 5,
  MIN_ADVANCE_NOTICE_HOURS: 1
} as const;

// Maintenance history retention periods (in days)
export const MAINTENANCE_HISTORY_RETENTION_PERIODS = {
  [MAINTENANCE_IMPACT_LEVELS.NONE]: 7,
  [MAINTENANCE_IMPACT_LEVELS.LOW]: 30,
  [MAINTENANCE_IMPACT_LEVELS.MEDIUM]: 90,
  [MAINTENANCE_IMPACT_LEVELS.HIGH]: 180,
  [MAINTENANCE_IMPACT_LEVELS.CRITICAL]: 365
} as const;

// Maintenance error codes
export const MAINTENANCE_ERROR_CODES = {
  SCHEDULING_CONFLICT: 'SCHEDULING_CONFLICT',
  RESOURCE_UNAVAILABLE: 'RESOURCE_UNAVAILABLE',
  APPROVAL_REQUIRED: 'APPROVAL_REQUIRED',
  EXECUTION_FAILED: 'EXECUTION_FAILED',
  TIMEOUT_EXCEEDED: 'TIMEOUT_EXCEEDED',
  INVALID_CONFIGURATION: 'INVALID_CONFIGURATION'
} as const;

export type MaintenanceErrorCode = typeof MAINTENANCE_ERROR_CODES[keyof typeof MAINTENANCE_ERROR_CODES];

// Maintenance log levels
export const MAINTENANCE_LOG_LEVELS = {
  DEBUG: 'debug',
  INFO: 'info',
  WARNING: 'warning',
  ERROR: 'error',
  CRITICAL: 'critical'
} as const;

export type MaintenanceLogLevel = typeof MAINTENANCE_LOG_LEVELS[keyof typeof MAINTENANCE_LOG_LEVELS];

// Export all constants as a single object for convenience
export const MAINTENANCE_CONSTANTS = {
  PRIORITIES: MAINTENANCE_PRIORITIES,
  STATUSES: MAINTENANCE_STATUSES,
  TYPES: MAINTENANCE_TYPES,
  RECURRENCE_PATTERNS: MAINTENANCE_RECURRENCE_PATTERNS,
  EXECUTION_WINDOWS: MAINTENANCE_EXECUTION_WINDOWS,
  NOTIFICATION_SETTINGS: MAINTENANCE_NOTIFICATION_SETTINGS,
  DEFAULT_DURATIONS: DEFAULT_MAINTENANCE_DURATIONS,
  IMPACT_LEVELS: MAINTENANCE_IMPACT_LEVELS,
  APPROVAL_REQUIREMENTS: MAINTENANCE_APPROVAL_REQUIREMENTS,
  RESOURCE_REQUIREMENTS: MAINTENANCE_RESOURCE_REQUIREMENTS,
  SCHEDULING_CONSTRAINTS: MAINTENANCE_SCHEDULING_CONSTRAINTS,
  HISTORY_RETENTION_PERIODS: MAINTENANCE_HISTORY_RETENTION_PERIODS,
  ERROR_CODES: MAINTENANCE_ERROR_CODES,
  LOG_LEVELS: MAINTENANCE_LOG_LEVELS
} as const;