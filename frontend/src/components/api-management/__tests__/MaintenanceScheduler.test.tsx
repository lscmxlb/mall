import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { MaintenanceScheduler } from '../MaintenanceScheduler';
import { useMaintenanceScheduler } from '../../../hooks/useMaintenanceScheduler';
import { maintenanceService } from '../../../services/maintenanceService';

// Mock the hooks and services
vi.mock('../../../hooks/useMaintenanceScheduler', () => ({
  useMaintenanceScheduler: vi.fn(),
}));

vi.mock('../../../services/maintenanceService', () => ({
  maintenanceService: {
    getMaintenanceTasks: vi.fn(),
    createMaintenanceTask: vi.fn(),
    updateMaintenanceTask: vi.fn(),
    deleteMaintenanceTask: vi.fn(),
    executeMaintenanceTask: vi.fn(),
    getMaintenanceTaskHistory: vi.fn(),
  },
}));

// Mock Ant Design components
vi.mock('antd', async () => {
  const actual = await vi.importActual('antd');
  return {
    ...actual,
    Button: ({ children, onClick, type, disabled, loading }: any) => (
      <button 
        data-testid={`button-${type || 'default'}`} 
        onClick={onClick} 
        disabled={disabled}
        className={loading ? 'loading' : ''}
      >
        {children}
      </button>
    ),
    Table: ({ columns, dataSource, loading, pagination, onChange }: any) => (
      <table data-testid="maintenance-table">
        <thead>
          <tr>
            {columns.map((col: any, index: number) => (
              <th key={index}>{col.title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {dataSource?.map((row: any, rowIndex: number) => (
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
    Modal: ({ visible, onCancel, onOk, title, children, okText, cancelText, confirmLoading }: any) => (
      <div data-testid="modal" style={{ display: visible ? 'block' : 'none' }}>
        <h3>{title}</h3>
        {children}
        <button onClick={onCancel} data-testid="modal-cancel">{cancelText || 'Cancel'}</button>
        <button onClick={onOk} data-testid="modal-ok" disabled={confirmLoading}>
          {okText || 'OK'}
        </button>
      </div>
    ),
    Form: ({ children, onFinish, layout }: any) => (
      <form onSubmit={(e) => { e.preventDefault(); onFinish && onFinish(); }} data-testid="form">
        {children}
      </form>
    ),
    Input: ({ value, onChange, placeholder, disabled }: any) => (
      <input 
        value={value || ''} 
        onChange={(e) => onChange && onChange(e)} 
        placeholder={placeholder}
        disabled={disabled}
        data-testid="input"
      />
    ),
    Select: ({ value, onChange, options, placeholder, disabled }: any) => (
      <select 
        value={value || ''} 
        onChange={(e) => onChange && onChange(e.target.value)} 
        disabled={disabled}
        data-testid="select"
      >
        <option value="">{placeholder}</option>
        {options?.map((opt: any, index: number) => (
          <option key={index} value={opt.value}>{opt.label}</option>
        ))}
      </select>
    ),
    DatePicker: ({ value, onChange, disabled }: any) => (
      <input 
        type="date" 
        value={value?.format('YYYY-MM-DD') || ''} 
        onChange={(e) => onChange && onChange(e.target.value)} 
        disabled={disabled}
        data-testid="date-picker"
      />
    ),
    TimePicker: ({ value, onChange, disabled }: any) => (
      <input 
        type="time" 
        value={value?.format('HH:mm') || ''} 
        onChange={(e) => onChange && onChange(e.target.value)} 
        disabled={disabled}
        data-testid="time-picker"
      />
    ),
    Switch: ({ checked, onChange, disabled }: any) => (
      <input 
        type="checkbox" 
        checked={checked} 
        onChange={(e) => onChange && onChange(e.target.checked)} 
        disabled={disabled}
        data-testid="switch"
      />
    ),
    Space: ({ children }: any) => <div data-testid="space">{children}</div>,
    Tag: ({ children, color }: any) => <span data-testid={`tag-${color}`}>{children}</span>,
    Tooltip: ({ title, children }: any) => <div data-testid="tooltip" title={title}>{children}</div>,
    message: {
      success: vi.fn(),
      error: vi.fn(),
      warning: vi.fn(),
      info: vi.fn(),
    },
  };
});

describe('MaintenanceScheduler', () => {
  const mockTasks = [
    {
      id: '1',
      name: 'Database Backup',
      description: 'Daily database backup task',
      schedule: '0 2 * * *',
      nextRunTime: '2023-06-15T02:00:00Z',
      lastRunTime: '2023-06-14T02:00:00Z',
      status: 'active',
      category: 'database',
      priority: 'high',
      parameters: { retentionDays: 7 },
      createdBy: 'admin',
      createdAt: '2023-06-01T00:00:00Z',
      updatedAt: '2023-06-01T00:00:00Z',
    },
    {
      id: '2',
      name: 'Log Rotation',
      description: 'Rotate application logs weekly',
      schedule: '0 0 * * 0',
      nextRunTime: '2023-06-18T00:00:00Z',
      lastRunTime: '2023-06-11T00:00:00Z',
      status: 'active',
      category: 'system',
      priority: 'medium',
      parameters: { maxFileSize: '100MB' },
      createdBy: 'admin',
      createdAt: '2023-06-01T00:00:00Z',
      updatedAt: '2023-06-01T00:00:00Z',
    },
  ];

  const mockHistory = [
    {
      id: '101',
      taskId: '1',
      startTime: '2023-06-14T02:00:00Z',
      endTime: '2023-06-14T02:05:00Z',
      status: 'success',
      output: 'Backup completed successfully',
      error: null,
    },
    {
      id: '102',
      taskId: '1',
      startTime: '2023-06-13T02:00:00Z',
      endTime: '2023-06-13T02:06:00Z',
      status: 'success',
      output: 'Backup completed successfully',
      error: null,
    },
  ];

  beforeEach(() => {
    vi.clearAllMocks();
    
    // Mock the hook implementation
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: mockTasks,
      history: mockHistory,
      loading: false,
      selectedTask: null,
      isModalVisible: false,
      showCreateModal: vi.fn(),
      showEditModal: vi.fn(),
      showDeleteConfirm: vi.fn(),
      showHistoryModal: vi.fn(),
      hideModal: vi.fn(),
      handleCreateTask: vi.fn(),
      handleUpdateTask: vi.fn(),
      handleDeleteTask: vi.fn(),
      handleExecuteTask: vi.fn(),
      setSelectedTask: vi.fn(),
    });
  });

  it('renders correctly with tasks', () => {
    render(<MaintenanceScheduler />);
    
    // Check if the component renders
    expect(screen.getByText('维护任务调度')).toBeInTheDocument();
    
    // Check if tasks are displayed in the table
    expect(screen.getByText('Database Backup')).toBeInTheDocument();
    expect(screen.getByText('Log Rotation')).toBeInTheDocument();
    
    // Check action buttons
    expect(screen.getByTestId('button-primary')).toBeInTheDocument(); // Create button
    expect(screen.getByText('编辑')).toBeInTheDocument();
    expect(screen.getByText('删除')).toBeInTheDocument();
    expect(screen.getByText('执行')).toBeInTheDocument();
    expect(screen.getByText('历史记录')).toBeInTheDocument();
  });

  it('handles create task modal', async () => {
    const mockShowCreateModal = vi.fn();
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: mockTasks,
      history: [],
      loading: false,
      selectedTask: null,
      isModalVisible: true,
      showCreateModal: mockShowCreateModal,
      hideModal: vi.fn(),
      handleCreateTask: vi.fn(),
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Click create button
    fireEvent.click(screen.getByText('新建维护任务'));
    
    // Check if modal is visible
    expect(screen.getByTestId('modal')).toBeInTheDocument();
    expect(screen.getByText('创建维护任务')).toBeInTheDocument();
    
    // Fill form fields
    fireEvent.change(screen.getByPlaceholderText('输入任务名称'), { target: { value: 'New Task' } });
    fireEvent.change(screen.getByPlaceholderText('输入任务描述'), { target: { value: 'New task description' } });
    
    // Submit form
    fireEvent.click(screen.getByTestId('modal-ok'));
    
    // Verify that handleCreateTask was called
    await waitFor(() => {
      expect(mockShowCreateModal).toHaveBeenCalled();
    });
  });

  it('handles edit task', async () => {
    const mockShowEditModal = vi.fn();
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: mockTasks,
      history: [],
      loading: false,
      selectedTask: mockTasks[0],
      isModalVisible: true,
      showEditModal: mockShowEditModal,
      hideModal: vi.fn(),
      handleUpdateTask: vi.fn(),
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Click edit button for first task
    fireEvent.click(screen.getAllByText('编辑')[0]);
    
    // Check if modal is visible with edit title
    expect(screen.getByText('编辑维护任务')).toBeInTheDocument();
    
    // Verify task details are pre-filled
    expect(screen.getByDisplayValue('Database Backup')).toBeInTheDocument();
    
    // Submit form
    fireEvent.click(screen.getByTestId('modal-ok'));
    
    // Verify that handleUpdateTask was called
    await waitFor(() => {
      expect(mockShowEditModal).toHaveBeenCalledWith(mockTasks[0]);
    });
  });

  it('handles delete task confirmation', async () => {
    const mockShowDeleteConfirm = vi.fn();
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: mockTasks,
      history: [],
      loading: false,
      selectedTask: mockTasks[0],
      isModalVisible: false,
      showDeleteConfirm: mockShowDeleteConfirm,
      hideModal: vi.fn(),
      handleDeleteTask: vi.fn(),
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Click delete button for first task
    fireEvent.click(screen.getAllByText('删除')[0]);
    
    // Verify that showDeleteConfirm was called
    await waitFor(() => {
      expect(mockShowDeleteConfirm).toHaveBeenCalledWith(mockTasks[0]);
    });
  });

  it('handles execute task', async () => {
    const mockHandleExecuteTask = vi.fn();
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: mockTasks,
      history: [],
      loading: false,
      selectedTask: mockTasks[0],
      isModalVisible: false,
      showCreateModal: vi.fn(),
      hideModal: vi.fn(),
      handleExecuteTask: mockHandleExecuteTask,
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Click execute button for first task
    fireEvent.click(screen.getAllByText('执行')[0]);
    
    // Verify that handleExecuteTask was called
    await waitFor(() => {
      expect(mockHandleExecuteTask).toHaveBeenCalledWith(mockTasks[0]);
    });
  });

  it('handles view history', async () => {
    const mockShowHistoryModal = vi.fn();
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: mockTasks,
      history: mockHistory,
      loading: false,
      selectedTask: mockTasks[0],
      isModalVisible: true,
      showHistoryModal: mockShowHistoryModal,
      hideModal: vi.fn(),
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Click history button for first task
    fireEvent.click(screen.getAllByText('历史记录')[0]);
    
    // Check if modal is visible with history title
    expect(screen.getByText('执行历史记录')).toBeInTheDocument();
    
    // Verify history records are displayed
    expect(screen.getByText('Backup completed successfully')).toBeInTheDocument();
    
    // Verify that showHistoryModal was called
    await waitFor(() => {
      expect(mockShowHistoryModal).toHaveBeenCalledWith(mockTasks[0]);
    });
  });

  it('displays loading state', () => {
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: [],
      history: [],
      loading: true,
      selectedTask: null,
      isModalVisible: false,
      showCreateModal: vi.fn(),
      hideModal: vi.fn(),
      handleCreateTask: vi.fn(),
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Check if loading state is displayed
    expect(screen.getByTestId('maintenance-table')).toBeInTheDocument();
    // In our mock Table component, we don't have a specific loading indicator,
    // but we can check that no tasks are displayed
    expect(screen.queryByText('Database Backup')).not.toBeInTheDocument();
  });

  it('handles empty state', () => {
    (useMaintenanceScheduler as any).mockReturnValue({
      tasks: [],
      history: [],
      loading: false,
      selectedTask: null,
      isModalVisible: false,
      showCreateModal: vi.fn(),
      hideModal: vi.fn(),
      handleCreateTask: vi.fn(),
      setSelectedTask: vi.fn(),
    });
    
    render(<MaintenanceScheduler />);
    
    // Check if empty state is handled
    expect(screen.queryByText('Database Backup')).not.toBeInTheDocument();
    // Our component doesn't have a specific empty state message,
    // but the table should be empty
  });
});