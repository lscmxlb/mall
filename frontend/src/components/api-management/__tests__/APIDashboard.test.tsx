import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { APIDashboard } from '../APIDashboard';
import * as apiManagementService from '../../../services/apiManagementService';
import * as mockData from '../../../mock/apiData';

// Mock the service functions
vi.mock('../../../services/apiManagementService', () => ({
  getAPIStats: vi.fn(),
  getAPIUsageTrends: vi.fn(),
  getTopEndpoints: vi.fn(),
  getErrorRates: vi.fn(),
}));

// Mock Ant Design components
vi.mock('antd', async () => {
  const actual = await vi.importActual('antd');
  return {
    ...actual,
    Card: ({ children, title }: any) => <div data-testid="card" title={title}>{children}</div>,
    Statistic: ({ title, value }: any) => <div data-testid="statistic">{title}: {value}</div>,
    Table: ({ dataSource, columns }: any) => (
      <table data-testid="table">
        <thead>
          <tr>
            {columns.map((col: any, index: number) => (
              <th key={index}>{col.title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {dataSource.map((row: any, rowIndex: number) => (
            <tr key={rowIndex}>
              {columns.map((col: any, colIndex: number) => (
                <td key={colIndex}>{row[col.dataIndex]}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    ),
    Tabs: ({ items, defaultActiveKey }: any) => (
      <div data-testid="tabs">
        {items.map((item: any, index: number) => (
          <div key={index} data-testid={`tab-${item.key}`}>
            {item.label}
            {defaultActiveKey === item.key && item.children}
          </div>
        ))}
      </div>
    ),
    Spin: ({ spinning, children }: any) => <div data-testid="spin">{spinning ? 'Loading...' : children}</div>,
  };
});

describe('APIDashboard Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders loading state initially', () => {
    (apiManagementService.getAPIStats as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockAPIStats));
    
    render(<APIDashboard />);
    
    expect(screen.getByTestId('spin')).toBeInTheDocument();
    expect(screen.getByText('Loading...')).toBeInTheDocument();
  });

  it('renders API statistics after loading', async () => {
    (apiManagementService.getAPIStats as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockAPIStats));
    
    render(<APIDashboard />);
    
    await waitFor(() => {
      expect(screen.queryByTestId('spin')).not.toBeInTheDocument();
    });
    
    expect(screen.getByText('Total Requests')).toBeInTheDocument();
    expect(screen.getByText('12,547')).toBeInTheDocument();
    expect(screen.getByText('Success Rate')).toBeInTheDocument();
    expect(screen.getByText('98.7%')).toBeInTheDocument();
    expect(screen.getByText('Avg Response Time')).toBeInTheDocument();
    expect(screen.getByText('125ms')).toBeInTheDocument();
    expect(screen.getByText('Active Endpoints')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
  });

  it('renders API usage trends chart', async () => {
    (apiManagementService.getAPIStats as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockAPIStats));
    (apiManagementService.getAPIUsageTrends as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockAPIUsageTrends));
    
    render(<APIDashboard />);
    
    await waitFor(() => {
      expect(screen.queryByTestId('spin')).not.toBeInTheDocument();
    });
    
    expect(screen.getByTestId('tab-usage')).toBeInTheDocument();
    // Note: We're not testing the actual chart rendering since we mocked Ant Design components
    // In a real test, we would use a library like @testing-library/user-event to interact with the chart
  });

  it('renders top endpoints table', async () => {
    (apiManagementService.getAPIStats as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockAPIStats));
    (apiManagementService.getTopEndpoints as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockTopEndpoints));
    
    render(<APIDashboard />);
    
    await waitFor(() => {
      expect(screen.queryByTestId('spin')).not.toBeInTheDocument();
    });
    
    expect(screen.getByTestId('tab-endpoints')).toBeInTheDocument();
    expect(screen.getByTestId('table')).toBeInTheDocument();
    
    // Check if table headers are rendered
    expect(screen.getByText('Endpoint')).toBeInTheDocument();
    expect(screen.getByText('Requests')).toBeInTheDocument();
    expect(screen.getByText('Avg Time')).toBeInTheDocument();
    expect(screen.getByText('Error Rate')).toBeInTheDocument();
    
    // Check if table data is rendered
    expect(screen.getByText('/api/users')).toBeInTheDocument();
    expect(screen.getByText('3,245')).toBeInTheDocument();
    expect(screen.getByText('110ms')).toBeInTheDocument();
    expect(screen.getByText('0.5%')).toBeInTheDocument();
  });

  it('renders error rates chart', async () => {
    (apiManagementService.getAPIStats as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockAPIStats));
    (apiManagementService.getErrorRates as vi.Mock).mockResolvedValue(Promise.resolve(mockData.mockErrorRates));
    
    render(<APIDashboard />);
    
    await waitFor(() => {
      expect(screen.queryByTestId('spin')).not.toBeInTheDocument();
    });
    
    expect(screen.getByTestId('tab-errors')).toBeInTheDocument();
    // Note: We're not testing the actual chart rendering since we mocked Ant Design components
  });

  it('handles API errors gracefully', async () => {
    (apiManagementService.getAPIStats as vi.Mock).mockRejectedValue(new Error('Failed to fetch API stats'));
    
    render(<APIDashboard />);
    
    await waitFor(() => {
      expect(screen.queryByTestId('spin')).not.toBeInTheDocument();
    });
    
    // In a real implementation, we would have error handling that displays an error message
    // Since we're using a simplified mock, we'll just check that the component doesn't crash
    expect(screen.getByTestId('card')).toBeInTheDocument();
  });
});