import { describe, it, expect, vi, beforeEach } from 'vitest';
import { 
  fetchAPIs, 
  fetchAPISpec, 
  updateAPISpec, 
  deleteAPI, 
  createAPI, 
  searchAPIs,
  getAPIStats,
  getEndpointMetrics
} from '../apiManagementService';
import { mockAPIs, mockAPISpec, mockAPIStats, mockEndpointMetrics } from '../../mock';

// Mock the axios instance
vi.mock('../../utils/axios', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn()
  }
}));

describe('API Management Service', () => {
  const mockAxios = require('../../utils/axios').default;
  
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('fetchAPIs', () => {
    it('should fetch APIs successfully', async () => {
      mockAxios.get.mockResolvedValue({ data: mockAPIs });
      
      const result = await fetchAPIs({ page: 1, pageSize: 10 });
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/apis', {
        params: { page: 1, page_size: 10 }
      });
      expect(result).toEqual(mockAPIs);
    });

    it('should handle API fetch error', async () => {
      mockAxios.get.mockRejectedValue(new Error('Network error'));
      
      await expect(fetchAPIs({ page: 1, pageSize: 10 }))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('fetchAPISpec', () => {
    it('should fetch API spec successfully', async () => {
      mockAxios.get.mockResolvedValue({ data: mockAPISpec });
      
      const result = await fetchAPISpec('api-123');
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/apis/api-123/spec');
      expect(result).toEqual(mockAPISpec);
    });

    it('should handle API spec fetch error', async () => {
      mockAxios.get.mockRejectedValue(new Error('Network error'));
      
      await expect(fetchAPISpec('api-123'))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('updateAPISpec', () => {
    it('should update API spec successfully', async () => {
      mockAxios.put.mockResolvedValue({ data: mockAPISpec });
      
      const result = await updateAPISpec('api-123', mockAPISpec);
      
      expect(mockAxios.put).toHaveBeenCalledWith('/api/apis/api-123/spec', mockAPISpec);
      expect(result).toEqual(mockAPISpec);
    });

    it('should handle API spec update error', async () => {
      mockAxios.put.mockRejectedValue(new Error('Network error'));
      
      await expect(updateAPISpec('api-123', mockAPISpec))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('deleteAPI', () => {
    it('should delete API successfully', async () => {
      mockAxios.delete.mockResolvedValue({ data: { success: true } });
      
      const result = await deleteAPI('api-123');
      
      expect(mockAxios.delete).toHaveBeenCalledWith('/api/apis/api-123');
      expect(result).toEqual({ success: true });
    });

    it('should handle API deletion error', async () => {
      mockAxios.delete.mockRejectedValue(new Error('Network error'));
      
      await expect(deleteAPI('api-123'))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('createAPI', () => {
    it('should create API successfully', async () => {
      const newAPI = { name: 'Test API', description: 'Test Description' };
      mockAxios.post.mockResolvedValue({ data: { ...newAPI, id: 'api-456' } });
      
      const result = await createAPI(newAPI);
      
      expect(mockAxios.post).toHaveBeenCalledWith('/api/apis', newAPI);
      expect(result).toEqual({ ...newAPI, id: 'api-456' });
    });

    it('should handle API creation error', async () => {
      mockAxios.post.mockRejectedValue(new Error('Network error'));
      
      await expect(createAPI({ name: 'Test API', description: 'Test Description' }))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('searchAPIs', () => {
    it('should search APIs successfully', async () => {
      mockAxios.get.mockResolvedValue({ data: mockAPIs });
      
      const result = await searchAPIs('test', { page: 1, pageSize: 10 });
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/apis/search', {
        params: { query: 'test', page: 1, page_size: 10 }
      });
      expect(result).toEqual(mockAPIs);
    });

    it('should handle API search error', async () => {
      mockAxios.get.mockRejectedValue(new Error('Network error'));
      
      await expect(searchAPIs('test', { page: 1, pageSize: 10 }))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('getAPIStats', () => {
    it('should get API stats successfully', async () => {
      mockAxios.get.mockResolvedValue({ data: mockAPIStats });
      
      const result = await getAPIStats('api-123', { days: 7 });
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/apis/api-123/stats', {
        params: { days: 7 }
      });
      expect(result).toEqual(mockAPIStats);
    });

    it('should handle API stats fetch error', async () => {
      mockAxios.get.mockRejectedValue(new Error('Network error'));
      
      await expect(getAPIStats('api-123', { days: 7 }))
        .rejects
        .toThrow('Network error');
    });
  });

  describe('getEndpointMetrics', () => {
    it('should get endpoint metrics successfully', async () => {
      mockAxios.get.mockResolvedValue({ data: mockEndpointMetrics });
      
      const result = await getEndpointMetrics('api-123', 'endpoint-456', { days: 7 });
      
      expect(mockAxios.get).toHaveBeenCalledWith('/api/apis/api-123/endpoints/endpoint-456/metrics', {
        params: { days: 7 }
      });
      expect(result).toEqual(mockEndpointMetrics);
    });

    it('should handle endpoint metrics fetch error', async () => {
      mockAxios.get.mockRejectedValue(new Error('Network error'));
      
      await expect(getEndpointMetrics('api-123', 'endpoint-456', { days: 7 }))
        .rejects
        .toThrow('Network error');
    });
  });
});