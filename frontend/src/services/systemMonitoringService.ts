import { AxiosResponse } from 'axios';
import apiClient from './apiClient';

// Types for system monitoring
export interface SystemHealth {
  status: 'healthy' | 'warning' | 'critical';
  uptime: number;
  cpuUsage: number;
  memoryUsage: number;
  diskUsage: number;
  networkLatency: number;
  lastChecked: string;
}

export interface HealthMetric {
  timestamp: string;
  value: number;
  metricType: 'cpu' | 'memory' | 'disk' | 'network' | 'response_time';
}

export interface AlertConfig {
  id: string;
  name: string;
  metric: 'cpu' | 'memory' | 'disk' | 'network' | 'response_time' | 'error_rate';
  threshold: number;
  operator: '>' | '<' | '>=' | '<=' | '==';
  enabled: boolean;
  notificationChannels: string[];
  description: string;
}

export interface MaintenanceTask {
  id: string;
  title: string;
  description: string;
  scheduledTime: string;
  status: 'pending' | 'in_progress' | 'completed' | 'cancelled';
  priority: 'low' | 'medium' | 'high' | 'critical';
  assignedTo: string;
  category: 'database' | 'server' | 'network' | 'security' | 'application';
  estimatedDuration: number; // in minutes
  requiresApproval: boolean;
  approvalStatus: 'pending' | 'approved' | 'rejected';
  approver: string | null;
  completedAt: string | null;
}

// API endpoints for system monitoring
const SYSTEM_MONITORING_ENDPOINTS = {
  HEALTH: '/api/v1/system/health',
  METRICS: '/api/v1/system/metrics',
  ALERTS: '/api/v1/system/alerts',
  MAINTENANCE: '/api/v1/system/maintenance',
};

// Get current system health status
export const getSystemHealth = async (): Promise<SystemHealth> => {
  try {
    const response: AxiosResponse<SystemHealth> = await apiClient.get(
      SYSTEM_MONITORING_ENDPOINTS.HEALTH
    );
    return response.data;
  } catch (error) {
    console.error('Error fetching system health:', error);
    throw error;
  }
};

// Get historical metrics for a specific metric type
export const getMetrics = async (
  metricType: HealthMetric['metricType'],
  startTime: string,
  endTime: string
): Promise<HealthMetric[]> => {
  try {
    const response: AxiosResponse<HealthMetric[]> = await apiClient.get(
      `${SYSTEM_MONITORING_ENDPOINTS.METRICS}/${metricType}`,
      {
        params: {
          start_time: startTime,
          end_time: endTime,
        },
      }
    );
    return response.data;
  } catch (error) {
    console.error('Error fetching metrics:', error);
    throw error;
  }
};

// Get all alert configurations
export const getAlertConfigs = async (): Promise<AlertConfig[]> => {
  try {
    const response: AxiosResponse<AlertConfig[]> = await apiClient.get(
      SYSTEM_MONITORING_ENDPOINTS.ALERTS
    );
    return response.data;
  } catch (error) {
    console.error('Error fetching alert configs:', error);
    throw error;
  }
};

// Create a new alert configuration
export const createAlertConfig = async (
  config: Omit<AlertConfig, 'id'>
): Promise<AlertConfig> => {
  try {
    const response: AxiosResponse<AlertConfig> = await apiClient.post(
      SYSTEM_MONITORING_ENDPOINTS.ALERTS,
      config
    );
    return response.data;
  } catch (error) {
    console.error('Error creating alert config:', error);
    throw error;
  }
};

// Update an existing alert configuration
export const updateAlertConfig = async (
  id: string,
  config: Partial<AlertConfig>
): Promise<AlertConfig> => {
  try {
    const response: AxiosResponse<AlertConfig> = await apiClient.patch(
      `${SYSTEM_MONITORING_ENDPOINTS.ALERTS}/${id}`,
      config
    );
    return response.data;
  } catch (error) {
    console.error('Error updating alert config:', error);
    throw error;
  }
};

// Delete an alert configuration
export const deleteAlertConfig = async (id: string): Promise<void> => {
  try {
    await apiClient.delete(`${SYSTEM_MONITORING_ENDPOINTS.ALERTS}/${id}`);
  } catch (error) {
    console.error('Error deleting alert config:', error);
    throw error;
  }
};

// Get all maintenance tasks
export const getMaintenanceTasks = async (): Promise<MaintenanceTask[]> => {
  try {
    const response: AxiosResponse<MaintenanceTask[]> = await apiClient.get(
      SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE
    );
    return response.data;
  } catch (error) {
    console.error('Error fetching maintenance tasks:', error);
    throw error;
  }
};

// Create a new maintenance task
export const createMaintenanceTask = async (
  task: Omit<MaintenanceTask, 'id' | 'status' | 'approvalStatus' | 'approver' | 'completedAt'>
): Promise<MaintenanceTask> => {
  try {
    const response: AxiosResponse<MaintenanceTask> = await apiClient.post(
      SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE,
      task
    );
    return response.data;
  } catch (error) {
    console.error('Error creating maintenance task:', error);
    throw error;
  }
};

// Update a maintenance task
export const updateMaintenanceTask = async (
  id: string,
  task: Partial<MaintenanceTask>
): Promise<MaintenanceTask> => {
  try {
    const response: AxiosResponse<MaintenanceTask> = await apiClient.patch(
      `${SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE}/${id}`,
      task
    );
    return response.data;
  } catch (error) {
    console.error('Error updating maintenance task:', error);
    throw error;
  }
};

// Delete a maintenance task
export const deleteMaintenanceTask = async (id: string): Promise<void> => {
  try {
    await apiClient.delete(`${SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE}/${id}`);
  } catch (error) {
    console.error('Error deleting maintenance task:', error);
    throw error;
  }
};

// Approve a maintenance task
export const approveMaintenanceTask = async (
  id: string,
  approver: string
): Promise<MaintenanceTask> => {
  try {
    const response: AxiosResponse<MaintenanceTask> = await apiClient.post(
      `${SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE}/${id}/approve`,
      { approver }
    );
    return response.data;
  } catch (error) {
    console.error('Error approving maintenance task:', error);
    throw error;
  }
};

// Reject a maintenance task
export const rejectMaintenanceTask = async (
  id: string,
  approver: string,
  reason: string
): Promise<MaintenanceTask> => {
  try {
    const response: AxiosResponse<MaintenanceTask> = await apiClient.post(
      `${SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE}/${id}/reject`,
      { approver, reason }
    );
    return response.data;
  } catch (error) {
    console.error('Error rejecting maintenance task:', error);
    throw error;
  }
};

// Execute a maintenance task
export const executeMaintenanceTask = async (
  id: string,
  executor: string
): Promise<MaintenanceTask> => {
  try {
    const response: AxiosResponse<MaintenanceTask> = await apiClient.post(
      `${SYSTEM_MONITORING_ENDPOINTS.MAINTENANCE}/${id}/execute`,
      { executor }
    );
    return response.data;
  } catch (error) {
    console.error('Error executing maintenance task:', error);
    throw error;
  }
};

// Get system logs for analysis
export const getSystemLogs = async (
  startTime: string,
  endTime: string,
  level?: 'info' | 'warning' | 'error' | 'critical',
  source?: string
): Promise<any[]> => {
  try {
    const params: any = {
      start_time: startTime,
      end_time: endTime,
    };
    
    if (level) params.level = level;
    if (source) params.source = source;
    
    const response: AxiosResponse<any[]> = await apiClient.get(
      '/api/v1/system/logs',
      { params }
    );
    return response.data;
  } catch (error) {
    console.error('Error fetching system logs:', error);
    throw error;
  }
};

// Export all service functions
export default {
  getSystemHealth,
  getMetrics,
  getAlertConfigs,
  createAlertConfig,
  updateAlertConfig,
  deleteAlertConfig,
  getMaintenanceTasks,
  createMaintenanceTask,
  updateMaintenanceTask,
  deleteMaintenanceTask,
  approveMaintenanceTask,
  rejectMaintenanceTask,
  executeMaintenanceTask,
  getSystemLogs,
};