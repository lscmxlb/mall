import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { 
  fetchSystemHealth, 
  fetchSystemMetrics, 
  fetchAlerts, 
  acknowledgeAlert, 
  fetchResourceUsage,
  fetchServiceStatus,
  fetchSystemLogs
} from '../systemMonitoringService';

// Mock the axios instance
vi.mock('../../utils/axios', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
  },
}));

describe('systemMonitoringService', () => {
  const mockAxios = require('../../utils/axios').default;
  
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('fetchSystemHealth', () => {
    it('should fetch system health data successfully', async () => {
      const mockResponse = {
        status: 'healthy',
        uptime: 86400,
        lastChecked: new Date().toISOString(),
        services: [
          { name: 'database', status: 'healthy' },
          { name: 'cache', status: 'healthy' },
          { name: 'message-queue', status: 'degraded' },
        ],
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchSystemHealth();
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/health');
      expect(result).toEqual(mockResponse);
    });

    it('should handle errors when fetching system health', async () => {
      const mockError = new Error('Network error');
      mockAxios.get.mockRejectedValue(mockError);
      
      await expect(fetchSystemHealth()).rejects.toThrow('Network error');
    });
  });

  describe('fetchSystemMetrics', () => {
    it('should fetch system metrics with default parameters', async () => {
      const mockResponse = {
        cpu: { usage: 45.2, cores: 4 },
        memory: { total: 16384, used: 8192, free: 8192 },
        disk: { total: 512000, used: 256000, free: 256000 },
        network: { in: 1024, out: 512 },
        timestamp: new Date().toISOString(),
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchSystemMetrics();
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/metrics', {
        params: { timeframe: '1h', interval: '5m' }
      });
      expect(result).toEqual(mockResponse);
    });

    it('should fetch system metrics with custom parameters', async () => {
      const mockResponse = {
        cpu: { usage: 65.7, cores: 4 },
        memory: { total: 16384, used: 12288, free: 4096 },
        disk: { total: 512000, used: 384000, free: 128000 },
        network: { in: 2048, out: 1024 },
        timestamp: new Date().toISOString(),
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchSystemMetrics('24h', '1h');
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/metrics', {
        params: { timeframe: '24h', interval: '1h' }
      });
      expect(result).toEqual(mockResponse);
    });
  });

  describe('fetchAlerts', () => {
    it('should fetch alerts with default parameters', async () => {
      const mockResponse = {
        alerts: [
          {
            id: 'alert-1',
            severity: 'critical',
            message: 'Database connection failed',
            timestamp: new Date().toISOString(),
            acknowledged: false,
            source: 'database-service',
          },
          {
            id: 'alert-2',
            severity: 'warning',
            message: 'High CPU usage detected',
            timestamp: new Date().toISOString(),
            acknowledged: true,
            source: 'monitoring-service',
          },
        ],
        totalCount: 2,
        page: 1,
        pageSize: 20,
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchAlerts();
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/alerts', {
        params: { page: 1, pageSize: 20, severity: undefined }
      });
      expect(result).toEqual(mockResponse);
    });

    it('should fetch alerts with filters', async () => {
      const mockResponse = {
        alerts: [
          {
            id: 'alert-1',
            severity: 'critical',
            message: 'Database connection failed',
            timestamp: new Date().toISOString(),
            acknowledged: false,
            source: 'database-service',
          },
        ],
        totalCount: 1,
        page: 1,
        pageSize: 10,
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchAlerts(1, 10, 'critical');
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/alerts', {
        params: { page: 1, pageSize: 10, severity: 'critical' }
      });
      expect(result).toEqual(mockResponse);
    });
  });

  describe('acknowledgeAlert', () => {
    it('should acknowledge an alert successfully', async () => {
      const alertId = 'alert-1';
      const mockResponse = { success: true };
      
      mockAxios.post.mockResolvedValue({ data: mockResponse });
      
      const result = await acknowledgeAlert(alertId);
      
      expect(mockAxios.post).toHaveBeenCalledWith(`/api/v1/alerts/${alertId}/acknowledge`);
      expect(result).toEqual(mockResponse);
    });

    it('should handle errors when acknowledging an alert', async () => {
      const alertId = 'alert-1';
      const mockError = new Error('Failed to acknowledge alert');
      mockAxios.post.mockRejectedValue(mockError);
      
      await expect(acknowledgeAlert(alertId)).rejects.toThrow('Failed to acknowledge alert');
    });
  });

  describe('fetchResourceUsage', () => {
    it('should fetch resource usage data', async () => {
      const mockResponse = {
        resources: [
          {
            name: 'CPU',
            current: 45.2,
            threshold: 80,
            unit: '%',
            trend: 'stable',
          },
          {
            name: 'Memory',
            current: 8192,
            threshold: 14000,
            unit: 'MB',
            trend: 'increasing',
          },
          {
            name: 'Disk',
            current: 256000,
            threshold: 450000,
            unit: 'MB',
            trend: 'stable',
          },
        ],
        timestamp: new Date().toISOString(),
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchResourceUsage();
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/resources');
      expect(result).toEqual(mockResponse);
    });
  });

  describe('fetchServiceStatus', () => {
    it('should fetch service status data', async () => {
      const mockResponse = {
        services: [
          {
            name: 'auth-service',
            status: 'healthy',
            uptime: 86400,
            responseTime: 45,
            lastChecked: new Date().toISOString(),
          },
          {
            name: 'payment-service',
            status: 'degraded',
            uptime: 43200,
            responseTime: 250,
            lastChecked: new Date().toISOString(),
          },
          {
            name: 'notification-service',
            status: 'unhealthy',
            uptime: 0,
            responseTime: 0,
            lastChecked: new Date().toISOString(),
          },
        ],
        timestamp: new Date().toISOString(),
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchServiceStatus();
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/services');
      expect(result).toEqual(mockResponse);
    });
  });

  describe('fetchSystemLogs', () => {
    it('should fetch system logs with default parameters', async () => {
      const mockResponse = {
        logs: [
          {
            id: 'log-1',
            level: 'error',
            message: 'Failed to connect to database',
            timestamp: new Date().toISOString(),
            service: 'auth-service',
            details: { error: 'Connection timeout' },
          },
          {
            id: 'log-2',
            level: 'info',
            message: 'User login successful',
            timestamp: new Date().toISOString(),
            service: 'auth-service',
            details: { userId: 'user-123' },
          },
        ],
        totalCount: 2,
        page: 1,
        pageSize: 50,
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchSystemLogs();
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/logs', {
        params: { page: 1, pageSize: 50, level: undefined, service: undefined }
      });
      expect(result).toEqual(mockResponse);
    });

    it('should fetch system logs with filters', async () => {
      const mockResponse = {
        logs: [
          {
            id: 'log-1',
            level: 'error',
            message: 'Failed to connect to database',
            timestamp: new Date().toISOString(),
            service: 'auth-service',
            details: { error: 'Connection timeout' },
          },
        ],
        totalCount: 1,
        page: 1,
        pageSize: 10,
      };
      
      mockAxios.get.mockResolvedValue({ data: mockResponse });
      
      const result = await fetchSystemLogs(1, 10, 'error', 'auth-service');
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/v1/system/logs', {
        params: { page: 1, pageSize: 10, level: 'error', service: 'auth-service' }
      });
      expect(result).toEqual(mockResponse);
    });
  });
});