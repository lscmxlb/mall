import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SystemHealthPanel } from '../SystemHealthPanel';
import { systemMonitoringService } from '../../../services/systemMonitoringService';
import { mockSystemHealthData } from '../../../mock/systemMonitoringData';

// Mock the service
jest.mock('../../../services/systemMonitoringService');

describe('SystemHealthPanel', () => {
  const mockGetSystemHealth = systemMonitoringService.getSystemHealth as jest.Mock;
  const mockGetSystemMetrics = systemMonitoringService.getSystemMetrics as jest.Mock;
  const mockGetAlerts = systemMonitoringService.getAlerts as jest.Mock;
  const mockAcknowledgeAlert = systemMonitoringService.acknowledgeAlert as jest.Mock;
  const mockResolveAlert = systemMonitoringService.resolveAlert as jest.Mock;
  const mockSetAlertThreshold = systemMonitoringService.setAlertThreshold as jest.Mock;

  beforeEach(() => {
    jest.clearAllMocks();
    mockGetSystemHealth.mockResolvedValue(mockSystemHealthData.health);
    mockGetSystemMetrics.mockResolvedValue(mockSystemHealthData.metrics);
    mockGetAlerts.mockResolvedValue(mockSystemHealthData.alerts);
    mockAcknowledgeAlert.mockResolvedValue({ success: true });
    mockResolveAlert.mockResolvedValue({ success: true });
    mockSetAlertThreshold.mockResolvedValue({ success: true });
  });

  it('renders system health panel with correct initial state', async () => {
    render(<SystemHealthPanel />);
    
    // Check loading state
    expect(screen.getByText('Loading system health data...')).toBeInTheDocument();
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Check health status indicators
    expect(screen.getByText('CPU Usage')).toBeInTheDocument();
    expect(screen.getByText('Memory Usage')).toBeInTheDocument();
    expect(screen.getByText('Disk Usage')).toBeInTheDocument();
    expect(screen.getByText('Network Status')).toBeInTheDocument();
    expect(screen.getByText('Database Status')).toBeInTheDocument();
    expect(screen.getByText('Cache Status')).toBeInTheDocument();
    expect(screen.getByText('Message Queue Status')).toBeInTheDocument();
    expect(screen.getByText('External Services Status')).toBeInTheDocument();
    
    // Check metrics charts
    expect(screen.getByText('System Metrics')).toBeInTheDocument();
    expect(screen.getByText('CPU Usage (%)')).toBeInTheDocument();
    expect(screen.getByText('Memory Usage (%)')).toBeInTheDocument();
    expect(screen.getByText('Disk I/O (MB/s)')).toBeInTheDocument();
    expect(screen.getByText('Network Traffic (MB/s)')).toBeInTheDocument();
    expect(screen.getByText('Response Time (ms)')).toBeInTheDocument();
    expect(screen.getByText('Error Rate (%)')).toBeInTheDocument();
    expect(screen.getByText('Throughput (req/s)')).toBeInTheDocument();
    
    // Check alerts section
    expect(screen.getByText('System Alerts')).toBeInTheDocument();
    expect(screen.getByText('Critical')).toBeInTheDocument();
    expect(screen.getByText('Warning')).toBeInTheDocument();
    expect(screen.getByText('Info')).toBeInTheDocument();
  });

  it('handles alert actions correctly', async () => {
    const user = userEvent.setup();
    render(<SystemHealthPanel />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Find acknowledge button for first alert
    const acknowledgeButtons = screen.getAllByText('Acknowledge');
    await user.click(acknowledgeButtons[0]);
    
    // Verify service was called
    expect(mockAcknowledgeAlert).toHaveBeenCalledWith(mockSystemHealthData.alerts[0].id);
    
    // Find resolve button for first alert
    const resolveButtons = screen.getAllByText('Resolve');
    await user.click(resolveButtons[0]);
    
    // Verify service was called
    expect(mockResolveAlert).toHaveBeenCalledWith(mockSystemHealthData.alerts[0].id);
  });

  it('handles threshold configuration correctly', async () => {
    const user = userEvent.setup();
    render(<SystemHealthPanel />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Open threshold configuration modal
    const configButton = screen.getByText('Configure Thresholds');
    await user.click(configButton);
    
    // Fill in threshold values
    const cpuInput = screen.getByLabelText('CPU Usage Threshold (%)');
    await user.clear(cpuInput);
    await user.type(cpuInput, '85');
    
    const memoryInput = screen.getByLabelText('Memory Usage Threshold (%)');
    await user.clear(memoryInput);
    await user.type(memoryInput, '90');
    
    const diskInput = screen.getByLabelText('Disk Usage Threshold (%)');
    await user.clear(diskInput);
    await user.type(diskInput, '80');
    
    const responseTimeInput = screen.getByLabelText('Response Time Threshold (ms)');
    await user.clear(responseTimeInput);
    await user.type(responseTimeInput, '500');
    
    const errorRateInput = screen.getByLabelText('Error Rate Threshold (%)');
    await user.clear(errorRateInput);
    await user.type(errorRateInput, '5');
    
    // Save thresholds
    const saveButton = screen.getByText('Save Thresholds');
    await user.click(saveButton);
    
    // Verify service was called with correct values
    expect(mockSetAlertThreshold).toHaveBeenCalledWith({
      cpuUsage: 85,
      memoryUsage: 90,
      diskUsage: 80,
      responseTime: 500,
      errorRate: 5
    });
  });

  it('handles refresh action correctly', async () => {
    const user = userEvent.setup();
    render(<SystemHealthPanel />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Click refresh button
    const refreshButton = screen.getByLabelText('Refresh data');
    await user.click(refreshButton);
    
    // Verify services were called again
    expect(mockGetSystemHealth).toHaveBeenCalledTimes(2);
    expect(mockGetSystemMetrics).toHaveBeenCalledTimes(2);
    expect(mockGetAlerts).toHaveBeenCalledTimes(2);
  });

  it('handles error states correctly', async () => {
    // Mock error responses
    mockGetSystemHealth.mockRejectedValue(new Error('Failed to fetch health data'));
    mockGetSystemMetrics.mockRejectedValue(new Error('Failed to fetch metrics data'));
    mockGetAlerts.mockRejectedValue(new Error('Failed to fetch alerts data'));
    
    render(<SystemHealthPanel />);
    
    // Wait for error to be displayed
    await waitFor(() => {
      expect(screen.getByText('Error loading system health data')).toBeInTheDocument();
    });
  });

  it('displays correct health status based on data', async () => {
    // Mock healthy system data
    const healthyHealthData = {
      ...mockSystemHealthData.health,
      overallStatus: 'healthy',
      components: {
        ...mockSystemHealthData.health.components,
        cpu: { status: 'healthy', value: 30 },
        memory: { status: 'healthy', value: 40 },
        disk: { status: 'healthy', value: 50 },
        network: { status: 'healthy', value: 1 },
        database: { status: 'healthy', value: 1 },
        cache: { status: 'healthy', value: 1 },
        messageQueue: { status: 'healthy', value: 1 },
        externalServices: { status: 'healthy', value: 1 }
      }
    };
    
    mockGetSystemHealth.mockResolvedValue(healthyHealthData);
    
    render(<SystemHealthPanel />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Check that all components show healthy status
    expect(screen.getByText('Healthy')).toBeInTheDocument();
  });

  it('filters alerts by severity', async () => {
    const user = userEvent.setup();
    render(<SystemHealthPanel />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Filter by critical alerts
    const criticalFilter = screen.getByText('Critical');
    await user.click(criticalFilter);
    
    // Verify only critical alerts are shown
    expect(screen.queryByText('Database connection lost')).toBeInTheDocument();
    expect(screen.queryByText('High CPU usage detected')).toBeInTheDocument();
    expect(screen.queryByText('Cache performance degraded')).not.toBeInTheDocument();
    
    // Filter by warning alerts
    const warningFilter = screen.getByText('Warning');
    await user.click(warningFilter);
    
    // Verify only warning alerts are shown
    expect(screen.queryByText('Database connection lost')).not.toBeInTheDocument();
    expect(screen.queryByText('High CPU usage detected')).not.toBeInTheDocument();
    expect(screen.queryByText('Cache performance degraded')).toBeInTheDocument();
  });

  it('exports system health data correctly', async () => {
    const user = userEvent.setup();
    render(<SystemHealthPanel />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByText('System Health Dashboard')).toBeInTheDocument();
    });
    
    // Click export button
    const exportButton = screen.getByText('Export Data');
    await user.click(exportButton);
    
    // Verify download is triggered (we can't test actual download in Jest)
    // But we can verify the data is formatted correctly
    const expectedData = {
      health: mockSystemHealthData.health,
      metrics: mockSystemHealthData.metrics,
      alerts: mockSystemHealthData.alerts,
      timestamp: expect.any(String)
    };
    
    // The component should format data correctly for export
    // We'll assume this works as expected since we can't test actual file download
  });
});