import { useState, useEffect, useCallback } from 'react';
import { 
  EndpointMetrics, 
  EndpointStatus, 
  AlertConfig, 
  TimeRange, 
  EndpointFilter 
} from '../types/apiManagement';
import { 
  fetchEndpointMetrics, 
  fetchEndpointStatus, 
  updateAlertConfig,
  getEndpointHistory,
  getEndpointAlerts
} from '../services/apiManagementService';
import { formatTimeRange, calculateMetrics } from '../utils/apiManagementUtils';
import { ENDPOINT_MONITOR_DEFAULTS } from '../constants/apiManagementConstants';

/**
 * Custom hook for managing endpoint monitoring functionality
 * Provides state management, data fetching, and business logic for the EndpointMonitor component
 */
export const useEndpointMonitor = () => {
  // State for endpoint metrics
  const [metrics, setMetrics] = useState<EndpointMetrics[]>([]);
  const [loadingMetrics, setLoadingMetrics] = useState<boolean>(true);
  const [metricsError, setMetricsError] = useState<string | null>(null);
  
  // State for endpoint status
  const [status, setStatus] = useState<EndpointStatus[]>([]);
  const [loadingStatus, setLoadingStatus] = useState<boolean>(true);
  const [statusError, setStatusError] = useState<string | null>(null);
  
  // State for alerts
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loadingAlerts, setLoadingAlerts] = useState<boolean>(true);
  const [alertsError, setAlertsError] = useState<string | null>(null);
  
  // State for alert configuration
  const [alertConfig, setAlertConfig] = useState<AlertConfig>(ENDPOINT_MONITOR_DEFAULTS.alertConfig);
  const [savingAlertConfig, setSavingAlertConfig] = useState<boolean>(false);
  const [alertConfigError, setAlertConfigError] = useState<string | null>(null);
  
  // State for filters and time range
  const [timeRange, setTimeRange] = useState<TimeRange>(ENDPOINT_MONITOR_DEFAULTS.timeRange);
  const [filters, setFilters] = useState<EndpointFilter>(ENDPOINT_MONITOR_DEFAULTS.filters);
  const [refreshInterval, setRefreshInterval] = useState<number>(ENDPOINT_MONITOR_DEFAULTS.refreshInterval);
  
  // State for history
  const [history, setHistory] = useState<any[]>([]);
  const [loadingHistory, setLoadingHistory] = useState<boolean>(true);
  const [historyError, setHistoryError] = useState<string | null>(null);
  
  // Fetch metrics data
  const fetchMetricsData = useCallback(async () => {
    try {
      setLoadingMetrics(true);
      setMetricsError(null);
      
      const formattedTimeRange = formatTimeRange(timeRange);
      const metricsData = await fetchEndpointMetrics(formattedTimeRange, filters);
      setMetrics(metricsData);
    } catch (error) {
      console.error('Error fetching endpoint metrics:', error);
      setMetricsError('Failed to load endpoint metrics. Please try again later.');
    } finally {
      setLoadingMetrics(false);
    }
  }, [timeRange, filters]);
  
  // Fetch status data
  const fetchStatusData = useCallback(async () => {
    try {
      setLoadingStatus(true);
      setStatusError(null);
      
      const statusData = await fetchEndpointStatus(filters);
      setStatus(statusData);
    } catch (error) {
      console.error('Error fetching endpoint status:', error);
      setStatusError('Failed to load endpoint status. Please try again later.');
    } finally {
      setLoadingStatus(false);
    }
  }, [filters]);
  
  // Fetch alerts data
  const fetchAlertsData = useCallback(async () => {
    try {
      setLoadingAlerts(true);
      setAlertsError(null);
      
      const alertsData = await getEndpointAlerts(timeRange, filters);
      setAlerts(alertsData);
    } catch (error) {
      console.error('Error fetching endpoint alerts:', error);
      setAlertsError('Failed to load endpoint alerts. Please try again later.');
    } finally {
      setLoadingAlerts(false);
    }
  }, [timeRange, filters]);
  
  // Fetch history data
  const fetchHistoryData = useCallback(async () => {
    try {
      setLoadingHistory(true);
      setHistoryError(null);
      
      const historyData = await getEndpointHistory(timeRange, filters);
      setHistory(historyData);
    } catch (error) {
      console.error('Error fetching endpoint history:', error);
      setHistoryError('Failed to load endpoint history. Please try again later.');
    } finally {
      setLoadingHistory(false);
    }
  }, [timeRange, filters]);
  
  // Refresh all data
  const refreshAllData = useCallback(async () => {
    await Promise.all([
      fetchMetricsData(),
      fetchStatusData(),
      fetchAlertsData(),
      fetchHistoryData()
    ]);
  }, [fetchMetricsData, fetchStatusData, fetchAlertsData, fetchHistoryData]);
  
  // Handle time range change
  const handleTimeRangeChange = useCallback((newTimeRange: TimeRange) => {
    setTimeRange(newTimeRange);
  }, []);
  
  // Handle filter change
  const handleFilterChange = useCallback((newFilters: EndpointFilter) => {
    setFilters(newFilters);
  }, []);
  
  // Handle refresh interval change
  const handleRefreshIntervalChange = useCallback((newInterval: number) => {
    setRefreshInterval(newInterval);
  }, []);
  
  // Save alert configuration
  const saveAlertConfiguration = useCallback(async (newConfig: AlertConfig) => {
    try {
      setSavingAlertConfig(true);
      setAlertConfigError(null);
      
      await updateAlertConfig(newConfig);
      setAlertConfig(newConfig);
    } catch (error) {
      console.error('Error saving alert configuration:', error);
      setAlertConfigError('Failed to save alert configuration. Please try again later.');
    } finally {
      setSavingAlertConfig(false);
    }
  }, []);
  
  // Initialize data on mount and when dependencies change
  useEffect(() => {
    refreshAllData();
  }, [refreshAllData]);
  
  // Set up auto-refresh if enabled
  useEffect(() => {
    if (refreshInterval > 0) {
      const intervalId = setInterval(() => {
        refreshAllData();
      }, refreshInterval * 1000);
      
      return () => clearInterval(intervalId);
    }
  }, [refreshInterval, refreshAllData]);
  
  // Calculate derived metrics
  const derivedMetrics = calculateMetrics(metrics);
  
  return {
    // Data states
    metrics,
    status,
    alerts,
    history,
    alertConfig,
    derivedMetrics,
    
    // Loading states
    loadingMetrics,
    loadingStatus,
    loadingAlerts,
    loadingHistory,
    savingAlertConfig,
    
    // Error states
    metricsError,
    statusError,
    alertsError,
    historyError,
    alertConfigError,
    
    // Configuration states
    timeRange,
    filters,
    refreshInterval,
    
    // Actions
    refreshAllData,
    handleTimeRangeChange,
    handleFilterChange,
    handleRefreshIntervalChange,
    saveAlertConfiguration,
    
    // Derived data
    isHealthy: derivedMetrics?.healthScore && derivedMetrics.healthScore >= 80,
    totalEndpoints: status.length,
    activeEndpoints: status.filter(s => s.status === 'healthy').length,
    criticalAlerts: alerts.filter(a => a.severity === 'critical').length
  };
};