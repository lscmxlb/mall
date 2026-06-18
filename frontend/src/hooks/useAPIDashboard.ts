import { useState, useEffect } from 'react';
import { apiManagementService } from '../services';
import { APIEndpoint, APIStatistics, SystemHealthMetrics } from '../types';

/**
 * Custom hook for API Dashboard functionality
 * Manages state and data fetching for the API dashboard component
 */
export const useAPIDashboard = () => {
  const [endpoints, setEndpoints] = useState<APIEndpoint[]>([]);
  const [statistics, setStatistics] = useState<APIStatistics | null>(null);
  const [healthMetrics, setHealthMetrics] = useState<SystemHealthMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshInterval, setRefreshInterval] = useState<number>(60000); // Default: 60 seconds

  /**
   * Fetch all dashboard data
   */
  const fetchDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      // Fetch endpoints, statistics, and health metrics in parallel
      const [endpointsData, statsData, healthData] = await Promise.all([
        apiManagementService.getEndpoints(),
        apiManagementService.getAPIStatistics(),
        apiManagementService.getSystemHealth()
      ]);
      
      setEndpoints(endpointsData);
      setStatistics(statsData);
      setHealthMetrics(healthData);
    } catch (err) {
      console.error('Error fetching dashboard data:', err);
      setError('Failed to load dashboard data. Please try again later.');
    } finally {
      setLoading(false);
    }
  };

  /**
   * Refresh specific endpoint data
   */
  const refreshEndpoint = async (endpointId: string) => {
    try {
      const updatedEndpoint = await apiManagementService.getEndpoint(endpointId);
      setEndpoints(prev => 
        prev.map(ep => ep.id === endpointId ? updatedEndpoint : ep)
      );
    } catch (err) {
      console.error(`Error refreshing endpoint ${endpointId}:`, err);
      setError(`Failed to refresh endpoint data for ${endpointId}`);
    }
  };

  /**
   * Toggle auto-refresh
   */
  const toggleAutoRefresh = (enabled: boolean, interval?: number) => {
    if (enabled && interval) {
      setRefreshInterval(interval);
    }
  };

  // Initial data fetch and auto-refresh setup
  useEffect(() => {
    fetchDashboardData();
    
    // Set up auto-refresh if enabled
    const intervalId = setInterval(() => {
      fetchDashboardData();
    }, refreshInterval);
    
    return () => clearInterval(intervalId);
  }, [refreshInterval]);

  return {
    endpoints,
    statistics,
    healthMetrics,
    loading,
    error,
    fetchDashboardData,
    refreshEndpoint,
    toggleAutoRefresh,
    refreshInterval,
    setRefreshInterval
  };
};