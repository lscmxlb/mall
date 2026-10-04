import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { APISpecManager } from '../APISpecManager';
import * as apiManagementService from '../../../services/apiManagementService';
import * as mockData from '../../../mock/apiData';

// Mock the service functions
vi.mock('../../../services/apiManagementService', () => ({
  fetchAPISpecs: vi.fn(),
  createAPISpec: vi.fn(),
  updateAPISpec: vi.fn(),
  deleteAPISpec: vi.fn(),
  importOpenAPI: vi.fn(),
  exportOpenAPI: vi.fn(),
  validateAPISpec: vi.fn(),
}));

// Mock Ant Design components if needed
vi.mock('antd', async () => {
  const actual = await vi.importActual('antd');
  return {
    ...actual,
    message: {
      success: vi.fn(),
      error: vi.fn(),
      warning: vi.fn(),
    },
    notification: {
      open: vi.fn(),
    },
  };
});

describe('APISpecManager Component', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (apiManagementService.fetchAPISpecs as vi.Mock).mockResolvedValue(mockData.mockAPISpecs);
    (apiManagementService.createAPISpec as vi.Mock).mockResolvedValue(mockData.mockAPISpecs[0]);
    (apiManagementService.updateAPISpec as vi.Mock).mockResolvedValue(mockData.mockAPISpecs[0]);
    (apiManagementService.deleteAPISpec as vi.Mock).mockResolvedValue({ success: true });
    (apiManagementService.importOpenAPI as vi.Mock).mockResolvedValue(mockData.mockAPISpecs[0]);
    (apiManagementService.exportOpenAPI as vi.Mock).mockResolvedValue(mockData.mockOpenAPIExport);
    (apiManagementService.validateAPISpec as vi.Mock).mockResolvedValue({ valid: true, errors: [] });
  });

  it('renders correctly with initial state', async () => {
    render(<APISpecManager />);
    
    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('API规范管理')).toBeInTheDocument();
    });
    
    // Check if the table is rendered
    expect(screen.getByRole('table')).toBeInTheDocument();
    
    // Check if specs are displayed
    expect(screen.getByText('用户管理API')).toBeInTheDocument();
    expect(screen.getByText('订单管理API')).toBeInTheDocument();
    expect(screen.getByText('产品管理API')).toBeInTheDocument();
  });

  it('handles creating a new API spec', async () => {
    render(<APISpecManager />);
    
    // Click the "新建规范" button
    fireEvent.click(screen.getByText('新建规范'));
    
    // Fill in the form
    fireEvent.change(screen.getByLabelText('规范名称'), { target: { value: 'Test API' } });
    fireEvent.change(screen.getByLabelText('版本'), { target: { value: '1.0.0' } });
    fireEvent.change(screen.getByLabelText('描述'), { target: { value: 'Test API description' } });
    fireEvent.change(screen.getByLabelText('基础路径'), { target: { value: '/api/v1' } });
    
    // Submit the form
    fireEvent.click(screen.getByText('保存'));
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.createAPISpec).toHaveBeenCalledWith({
        name: 'Test API',
        version: '1.0.0',
        description: 'Test API description',
        basePath: '/api/v1',
        endpoints: [],
        securitySchemes: [],
        tags: [],
      });
    });
    
    // Check if success message is shown
    expect(screen.getByText('API规范创建成功')).toBeInTheDocument();
  });

  it('handles editing an existing API spec', async () => {
    render(<APISpecManager />);
    
    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('用户管理API')).toBeInTheDocument();
    });
    
    // Click the edit button for the first spec
    fireEvent.click(screen.getAllByLabelText('编辑')[0]);
    
    // Update the form
    fireEvent.change(screen.getByLabelText('规范名称'), { target: { value: 'Updated User API' } });
    
    // Submit the form
    fireEvent.click(screen.getByText('保存'));
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.updateAPISpec).toHaveBeenCalledWith(
        mockData.mockAPISpecs[0].id,
        expect.objectContaining({
          name: 'Updated User API',
        })
      );
    });
    
    // Check if success message is shown
    expect(screen.getByText('API规范更新成功')).toBeInTheDocument();
  });

  it('handles deleting an API spec', async () => {
    render(<APISpecManager />);
    
    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('用户管理API')).toBeInTheDocument();
    });
    
    // Click the delete button for the first spec
    fireEvent.click(screen.getAllByLabelText('删除')[0]);
    
    // Confirm the deletion in the modal
    fireEvent.click(screen.getByText('确认'));
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.deleteAPISpec).toHaveBeenCalledWith(mockData.mockAPISpecs[0].id);
    });
    
    // Check if success message is shown
    expect(screen.getByText('API规范删除成功')).toBeInTheDocument();
  });

  it('handles importing an OpenAPI specification', async () => {
    render(<APISpecManager />);
    
    // Click the "导入OpenAPI" button
    fireEvent.click(screen.getByText('导入OpenAPI'));
    
    // Simulate file selection
    const file = new File(['{"openapi":"3.0.0","info":{"title":"Test API"}}'], 'test-api.json', {
      type: 'application/json',
    });
    const input = screen.getByLabelText('选择OpenAPI文件');
    Object.defineProperty(input, 'files', {
      value: [file],
    });
    fireEvent.change(input);
    
    // Submit the form
    fireEvent.click(screen.getByText('导入'));
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.importOpenAPI).toHaveBeenCalled();
    });
    
    // Check if success message is shown
    expect(screen.getByText('OpenAPI规范导入成功')).toBeInTheDocument();
  });

  it('handles exporting an OpenAPI specification', async () => {
    render(<APISpecManager />);
    
    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('用户管理API')).toBeInTheDocument();
    });
    
    // Click the export button for the first spec
    fireEvent.click(screen.getAllByLabelText('导出')[0]);
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.exportOpenAPI).toHaveBeenCalledWith(mockData.mockAPISpecs[0].id);
    });
    
    // Check if success message is shown
    expect(screen.getByText('OpenAPI规范导出成功')).toBeInTheDocument();
  });

  it('handles validating an API spec', async () => {
    render(<APISpecManager />);
    
    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('用户管理API')).toBeInTheDocument();
    });
    
    // Click the validate button for the first spec
    fireEvent.click(screen.getAllByLabelText('验证')[0]);
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.validateAPISpec).toHaveBeenCalledWith(mockData.mockAPISpecs[0].id);
    });
    
    // Check if success message is shown
    expect(screen.getByText('API规范验证通过')).toBeInTheDocument();
  });

  it('handles validation errors', async () => {
    // Mock validation to return errors
    (apiManagementService.validateAPISpec as vi.Mock).mockResolvedValue({
      valid: false,
      errors: ['Missing required field: info.title', 'Invalid response code: 999'],
    });
    
    render(<APISpecManager />);
    
    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('用户管理API')).toBeInTheDocument();
    });
    
    // Click the validate button for the first spec
    fireEvent.click(screen.getAllByLabelText('验证')[0]);
    
    // Wait for the API call to complete
    await waitFor(() => {
      expect(apiManagementService.validateAPISpec).toHaveBeenCalledWith(mockData.mockAPISpecs[0].id);
    });
    
    // Check if error message is shown
    expect(screen.getByText('API规范验证失败')).toBeInTheDocument();
    expect(screen.getByText('Missing required field: info.title')).toBeInTheDocument();
    expect(screen.getByText('Invalid response code: 999')).toBeInTheDocument();
  });

  it('handles API errors gracefully', async () => {
    // Mock API to throw an error
    (apiManagementService.fetchAPISpecs as vi.Mock).mockRejectedValue(new Error('Network error'));
    
    render(<APISpecManager />);
    
    // Wait for error handling
    await waitFor(() => {
      expect(screen.getByText('加载API规范失败')).toBeInTheDocument();
    });
  });
});