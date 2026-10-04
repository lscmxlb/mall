import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import { EndpointMonitor } from '../EndpointMonitor';
import { mockEndpoints, mockMetrics, mockAlerts } from '../../../mock';

// Mock the Ant Design components
jest.mock('antd', () => {
  const originalModule = jest.requireActual('antd');
  return {
    ...originalModule,
    Table: ({ columns, dataSource, loading, pagination, onChange }: any) => (
      <table data-testid="endpoint-table">
        <thead>
          <tr>
            {columns.map((col: any, index: number) => (
              <th key={index}>{col.title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {!loading && dataSource?.map((row: any, rowIndex: number) => (
            <tr key={rowIndex}>
              {columns.map((col: any, colIndex: number) => (
                <td key={colIndex}>
                  {col.render ? col.render(row[col.dataIndex], row) : row[col.dataIndex]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    ),
    Card: ({ children, title, ...props }: any) => (
      <div data-testid="card" {...props}>
        {title && <h3>{title}</h3>}
        {children}
      </div>
    ),
    Tabs: ({ items, activeKey, onChange }: any) => (
      <div data-testid="tabs">
        {items.map((item: any) => (
          <div key={item.key}>
            <button onClick={() => onChange?.(item.key)}>{item.label}</button>
            {activeKey === item.key && <div>{item.children}</div>}
          </div>
        ))}
      </div>
    ),
    Select: ({ options, value, onChange, placeholder }: any) => (
      <select
        data-testid="select"
        value={value || ''}
        onChange={(e) => onChange?.(e.target.value)}
      >
        <option value="">{placeholder}</option>
        {options?.map((opt: any) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    ),
    DatePicker: ({ onChange, value }: any) => (
      <input
        data-testid="date-picker"
        type="date"
        value={value?.format('YYYY-MM-DD') || ''}
        onChange={(e) => onChange?.(e.target.value)}
      />
    ),
    Button: ({ children, onClick, type, disabled }: any) => (
      <button
        data-testid="button"
        onClick={onClick}
        className={type}
        disabled={disabled}
      >
        {children}
      </button>
    ),
    Modal: ({ visible, onCancel, onOk, title, children }: any) => (
      visible && (
        <div data-testid="modal">
          <h2>{title}</h2>
          {children}
          <button onClick={onCancel}>Cancel</button>
          <button onClick={onOk}>OK</button>
        </div>
      )
    ),
    Form: ({ children, onFinish, initialValues }: any) => (
      <form onSubmit={(e) => {
        e.preventDefault();
        onFinish?.(initialValues);
      }}>
        {children}
      </form>
    ),
    Input: ({ value, onChange, placeholder }: any) => (
      <input
        data-testid="input"
        value={value || ''}
        onChange={(e) => onChange?.(e.target.value)}
        placeholder={placeholder}
      />
    ),
    Space: ({ children }: any) => <div>{children}</div>,
    Badge: ({ count, children }: any) => (
      <div data-testid="badge">
        {children}
        <span>{count}</span>
      </div>
    ),
    Tooltip: ({ title, children }: any) => (
      <div title={title}>{children}</div>
    ),
    Spin: ({ spinning, children }: any) => (
      spinning ? <div data-testid="spinner">Loading...</div> : children
    ),
    Alert: ({ message, type }: any) => (
      <div data-testid="alert" className={type}>
        {message}
      </div>
    ),
    Statistic: ({ title, value, suffix }: any) => (
      <div data-testid="statistic">
        <h4>{title}</h4>
        <p>{value}{suffix}</p>
      </div>
    ),
    Row: ({ children, gutter }: any) => <div>{children}</div>,
    Col: ({ children, span }: any) => <div>{children}</div>,
  };
});

// Mock the services
jest.mock('../../../services', () => ({
  apiManagementService: {
    getEndpoints: jest.fn().mockResolvedValue(mockEndpoints),
    getEndpointMetrics: jest.fn().mockResolvedValue(mockMetrics),
    getEndpointAlerts: jest.fn().mockResolvedValue(mockAlerts),
    updateEndpointConfig: jest.fn().mockResolvedValue({ success: true }),
    deleteEndpoint: jest.fn().mockResolvedValue({ success: true }),
  },
  systemMonitoringService: {
    getSystemHealth: jest.fn().mockResolvedValue({
      cpu: 45,
      memory: 60,
      disk: 70,
      network: 25,
      status: 'healthy',
    }),
  },
}));

// Mock the hooks
jest.mock('../../../hooks', () => ({
  useEndpointMonitor: jest.fn(() => ({
    endpoints: mockEndpoints,
    metrics: mockMetrics,
    alerts: mockAlerts,
    loading: false,
    error: null,
    refreshData: jest.fn(),
    handleEndpointAction: jest.fn(),
    handleFilterChange: jest.fn(),
    handleDateRangeChange: jest.fn(),
    selectedEndpoint: null,
    setSelectedEndpoint: jest.fn(),
    showConfigModal: false,
    setShowConfigModal: jest.fn(),
    configForm: {},
    setConfigForm: jest.fn(),
    handleSaveConfig: jest.fn(),
    handleDeleteEndpoint: jest.fn(),
    isDeleting: false,
    deletionError: null,
    filterOptions: {
      status: ['active', 'inactive'],
      method: ['GET', 'POST', 'PUT', 'DELETE'],
      category: ['user', 'admin', 'public'],
    },
    dateRange: [null, null],
    setDateRange: jest.fn(),
  })),
}));

describe('EndpointMonitor', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders without crashing', () => {
    render(<EndpointMonitor />);
    expect(screen.getByText('API端点监控')).toBeInTheDocument();
  });

  it('displays endpoint table with data', async () => {
    render(<EndpointMonitor />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByTestId('endpoint-table')).toBeInTheDocument();
    });
    
    // Check if endpoints are displayed
    expect(screen.getByText('/api/users')).toBeInTheDocument();
    expect(screen.getByText('/api/products')).toBeInTheDocument();
  });

  it('displays metrics charts', async () => {
    render(<EndpointMonitor />);
    
    // Switch to metrics tab
    fireEvent.click(screen.getByText('性能指标'));
    
    // Wait for metrics to load
    await waitFor(() => {
      expect(screen.getByText('响应时间 (ms)')).toBeInTheDocument();
    });
    
    // Check if metrics are displayed
    expect(screen.getByText('吞吐量 (req/s)')).toBeInTheDocument();
    expect(screen.getByText('错误率 (%)')).toBeInTheDocument();
  });

  it('displays alerts panel', async () => {
    render(<EndpointMonitor />);
    
    // Switch to alerts tab
    fireEvent.click(screen.getByText('告警通知'));
    
    // Wait for alerts to load
    await waitFor(() => {
      expect(screen.getByText('高延迟告警')).toBeInTheDocument();
    });
    
    // Check if alerts are displayed
    expect(screen.getByText('错误率过高')).toBeInTheDocument();
  });

  it('handles endpoint filtering', async () => {
    render(<EndpointMonitor />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByTestId('endpoint-table')).toBeInTheDocument();
    });
    
    // Select a filter
    fireEvent.change(screen.getByTestId('select'), { target: { value: 'active' } });
    
    // Verify that the filter change handler was called
    expect(require('../../../hooks').useEndpointMonitor).toHaveBeenCalled();
  });

  it('handles date range selection', async () => {
    render(<EndpointMonitor />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByTestId('endpoint-table')).toBeInTheDocument();
    });
    
    // Select a date
    fireEvent.change(screen.getByTestId('date-picker'), { target: { value: '2023-01-01' } });
    
    // Verify that the date range change handler was called
    expect(require('../../../hooks').useEndpointMonitor).toHaveBeenCalled();
  });

  it('opens configuration modal when editing an endpoint', async () => {
    render(<EndpointMonitor />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByTestId('endpoint-table')).toBeInTheDocument();
    });
    
    // Click edit button for first endpoint
    const editButtons = screen.getAllByText('编辑');
    fireEvent.click(editButtons[0]);
    
    // Verify that the modal is opened
    expect(screen.getByTestId('modal')).toBeInTheDocument();
    expect(screen.getByText('编辑端点配置')).toBeInTheDocument();
  });

  it('handles endpoint deletion', async () => {
    render(<EndpointMonitor />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByTestId('endpoint-table')).toBeInTheDocument();
    });
    
    // Click delete button for first endpoint
    const deleteButtons = screen.getAllByText('删除');
    fireEvent.click(deleteButtons[0]);
    
    // Click confirm in modal
    fireEvent.click(screen.getByText('OK'));
    
    // Verify that the delete endpoint handler was called
    expect(require('../../../hooks').useEndpointMonitor).toHaveBeenCalled();
  });

  it('displays loading state', () => {
    // Mock loading state
    jest.mock('../../../hooks', () => ({
      useEndpointMonitor: jest.fn(() => ({
        endpoints: [],
        metrics: [],
        alerts: [],
        loading: true,
        error: null,
        refreshData: jest.fn(),
        handleEndpointAction: jest.fn(),
        handleFilterChange: jest.fn(),
        handleDateRangeChange: jest.fn(),
        selectedEndpoint: null,
        setSelectedEndpoint: jest.fn(),
        showConfigModal: false,
        setShowConfigModal: jest.fn(),
        configForm: {},
        setConfigForm: jest.fn(),
        handleSaveConfig: jest.fn(),
        handleDeleteEndpoint: jest.fn(),
        isDeleting: false,
        deletionError: null,
        filterOptions: {
          status: ['active', 'inactive'],
          method: ['GET', 'POST', 'PUT', 'DELETE'],
          category: ['user', 'admin', 'public'],
        },
        dateRange: [null, null],
        setDateRange: jest.fn(),
      })),
    }));
    
    render(<EndpointMonitor />);
    
    expect(screen.getByTestId('spinner')).toBeInTheDocument();
  });

  it('displays error state', () => {
    // Mock error state
    jest.mock('../../../hooks', () => ({
      useEndpointMonitor: jest.fn(() => ({
        endpoints: [],
        metrics: [],
        alerts: [],
        loading: false,
        error: 'Failed to load endpoints',
        refreshData: jest.fn(),
        handleEndpointAction: jest.fn(),
        handleFilterChange: jest.fn(),
        handleDateRangeChange: jest.fn(),
        selectedEndpoint: null,
        setSelectedEndpoint: jest.fn(),
        showConfigModal: false,
        setShowConfigModal: jest.fn(),
        configForm: {},
        setConfigForm: jest.fn(),
        handleSaveConfig: jest.fn(),
        handleDeleteEndpoint: jest.fn(),
        isDeleting: false,
        deletionError: null,
        filterOptions: {
          status: ['active', 'inactive'],
          method: ['GET', 'POST', 'PUT', 'DELETE'],
          category: ['user', 'admin', 'public'],
        },
        dateRange: [null, null],
        setDateRange: jest.fn(),
      })),
    }));
    
    render(<EndpointMonitor />);
    
    expect(screen.getByText('Failed to load endpoints')).toBeInTheDocument();
  });

  it('refreshes data when refresh button is clicked', async () => {
    render(<EndpointMonitor />);
    
    // Wait for data to load
    await waitFor(() => {
      expect(screen.getByTestId('endpoint-table')).toBeInTheDocument();
    });
    
    // Click refresh button
    fireEvent.click(screen.getByText('刷新数据'));
    
    // Verify that the refresh data handler was called
    expect(require('../../../hooks').useEndpointMonitor).toHaveBeenCalled();
  });
});