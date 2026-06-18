import { useState, useEffect, useCallback } from 'react';
import { 
  SystemHealthMetrics, 
  HealthStatus, 
  SystemComponent, 
  AlertConfig,
  MaintenanceTask
} from '../types/systemMonitoring';
import { 
  fetchSystemHealthMetrics,
  fetchSystemComponents,
  updateAlertConfiguration,
  acknowledgeAlert,
  getScheduledMaintenanceTasks,
  getActiveAlerts
} from '../services/systemMonitoringService';
import { useInterval } from './useInterval';

// Default refresh interval in milliseconds (30 seconds)
const DEFAULT_REFRESH_INTERVAL = 30000;

/**
 * Custom hook for managing system health panel state and interactions
 * @param refreshInterval - Optional refresh interval in milliseconds
 */
export const useSystemHealthPanel = (refreshInterval: number = DEFAULT_REFRESH_INTERVAL) => {
  // State for system health metrics
  const [metrics, setMetrics] = useState<SystemHealthMetrics | null>(null);
  
  // State for system components
  const [components, setComponents] = useState<SystemComponent[]>([]);
  
  // State for active alerts
  const [activeAlerts, setActiveAlerts] = useState<any[]>([]);
  
  // State for scheduled maintenance tasks
  const [scheduledTasks, setScheduledTasks] = useState<MaintenanceTask[]>([]);
  
  // Loading states
  const [loadingMetrics, setLoadingMetrics] = useState(true);
  const [loadingComponents, setLoadingComponents] = useState(true);
  const [loadingAlerts, setLoadingAlerts] = useState(true);
  const [loadingTasks, setLoadingTasks] = useState(true);
  
  // Error states
  const [error, setError] = useState<string | null>(null);
  
  // Alert configuration
  const [alertConfig, setAlertConfig] = useState<AlertConfig | null>(null);
  
  // Overall health status
  const [healthStatus, setHealthStatus] = useState<HealthStatus>('healthy');
  
  /**
   * Fetch all system health data
   */
  const fetchAllData = useCallback(async () => {
    try {
      setError(null);
      
      // Fetch metrics
      setLoadingMetrics(true);
      const metricsData = await fetchSystemHealthMetrics();
      setMetrics(metricsData);
      setLoadingMetrics(false);
      
      // Determine health status based on metrics
      if (metricsData) {
        if (metricsData.cpuUsage > 90 || metricsData.memoryUsage > 90 || metricsData.diskUsage > 90) {
          setHealthStatus('critical');
        } else if (metricsData.cpuUsage > 75 || metricsData.memoryUsage > 75 || metricsData.diskUsage > 75) {
          setHealthStatus('warning');
        } else {
          setHealthStatus('healthy');
        }
      }
      
      // Fetch components
      setLoadingComponents(true);
      const componentsData = await fetchSystemComponents();
      setComponents(componentsData);
      setLoadingComponents(false);
      
      // Fetch active alerts
      setLoadingAlerts(true);
      const alertsData = await getActiveAlerts();
      setActiveAlerts(alertsData);
      setLoadingAlerts(false);
      
      // Fetch scheduled maintenance tasks
      setLoadingTasks(true);
      const tasksData = await getScheduledMaintenanceTasks();
      setScheduledTasks(tasksData);
      setLoadingTasks(false);
    } catch (err) {
      console.error('Error fetching system health data:', err);
      setError(err instanceof Error ? err.message : 'Failed to fetch system health data');
      setLoadingMetrics(false);
      setLoadingComponents(false);
      setLoadingAlerts(false);
      setLoadingTasks(false);
    }
  }, []);
  
  /**
   * Initialize the hook by fetching initial data
   */
  useEffect(() => {
    fetchAllData();
  }, [fetchAllData]);
  
  /**
   * Set up interval for periodic data refresh
   */
  useInterval(() => {
    fetchAllData();
  }, refreshInterval);
  
  /**
   * Handle alert acknowledgment
   */
  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      await acknowledgeAlert(alertId);
      // Refresh alerts after acknowledgment
      const updatedAlerts = await getActiveAlerts();
      setActiveAlerts(updatedAlerts);
    } catch (err) {
      console.error('Error acknowledging alert:', err);
      setError(err instanceof Error ? err.message : 'Failed to acknowledge alert');
    }
  };
  
  /**
   * Update alert configuration
   */
  const handleUpdateAlertConfig = async (config: AlertConfig) => {
    try {
      const updatedConfig = await updateAlertConfiguration(config);
      setAlertConfig(updatedConfig);
    } catch (err) {
      console.error('Error updating alert configuration:', err);
      setError(err instanceof Error ? err.message : 'Failed to update alert configuration');
    }
  };
  
  /**
   * Get component status color based on health status
   */
  const getComponentStatusColor = (status: HealthStatus): string => {
    switch (status) {
      case 'healthy':
        return '#52c41a'; // Green
      case 'warning':
        return '#faad14'; // Yellow/Orange
      case 'critical':
        return '#f5222d'; // Red
      default:
        return '#bfbfbf'; // Gray
    }
  };
  
  /**
   * Get overall system status message
   */
  const getSystemStatusMessage = (): string => {
    switch (healthStatus) {
      case 'healthy':
        return '系统运行正常';
      case 'warning':
        return '系统存在警告';
      case 'critical':
        return '系统存在严重问题';
      default:
        return '系统状态未知';
    }
  };
  
  /**
   * Check if there are any critical issues
   */
  const hasCriticalIssues = (): boolean => {
    if (metrics) {
      return (
        metrics.cpuUsage > 90 || 
        metrics.memoryUsage > 90 || 
        metrics.diskUsage > 90 ||
        metrics.responseTime > 5000 // Response time over 5 seconds
      );
    }
    
    // Check components for critical status
    return components.some(component => component.status === 'critical');
  };
  
  /**
   * Get count of active alerts by severity
   */
  const getAlertCountsBySeverity = () => {
    const counts = {
      critical: 0,
      warning: 0,
      info: 0
    };
    
    activeAlerts.forEach(alert => {
      if (alert.severity === 'critical') {
        counts.critical++;
      } else if (alert.severity === 'warning') {
        counts.warning++;
      } else {
        counts.info++;
      }
    });
    
    return counts;
  };
  
  /**
   * Get upcoming maintenance tasks
   */
  const getUpcomingMaintenanceTasks = () => {
    const now = new Date();
    return scheduledTasks.filter(task => 
      new Date(task.scheduledTime) > now && 
      task.status === 'scheduled'
    ).sort((a, b) => 
      new Date(a.scheduledTime).getTime() - new Date(b.scheduledTime).getTime()
    );
  };
  
  return {
    // Data
    metrics,
    components,
    activeAlerts,
    scheduledTasks,
    alertConfig,
    healthStatus,
    
    // Loading states
    loadingMetrics,
    loadingComponents,
    loadingAlerts,
    loadingTasks,
    loading: loadingMetrics || loadingComponents || loadingAlerts || loadingTasks,
    
    // Error state
    error,
    
    // Actions
    refreshData: fetchAllData,
    acknowledgeAlert: handleAcknowledgeAlert,
    updateAlertConfig: handleUpdateAlertConfig,
    
    // Helper functions
    getComponentStatusColor,
    getSystemStatusMessage,
    hasCriticalIssues,
    getAlertCountsBySeverity,
    getUpcomingMaintenanceTasks
  };
};