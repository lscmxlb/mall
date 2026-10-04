import { APIEndpoint, APISpec, APIHealthStatus, MaintenanceTask } from '../types/apiManagement';
import { SystemHealthMetrics } from '../types/systemMonitoring';

/**
 * 格式化API端点URL
 */
export const formatEndpointUrl = (endpoint: APIEndpoint): string => {
  if (endpoint.basePath && endpoint.path) {
    return `${endpoint.basePath}${endpoint.path}`;
  }
  return endpoint.path || '';
};

/**
 * 计算API健康状态
 */
export const calculateAPIHealthStatus = (metrics: SystemHealthMetrics): APIHealthStatus => {
  // 响应时间阈值（毫秒）
  const responseTimeThreshold = 1000;
  
  // 错误率阈值（百分比）
  const errorRateThreshold = 5;
  
  // 可用性阈值（百分比）
  const availabilityThreshold = 99.9;
  
  let status: APIHealthStatus = 'healthy';
  let issues: string[] = [];
  
  // 检查响应时间
  if (metrics.responseTime > responseTimeThreshold) {
    issues.push(`响应时间过高: ${metrics.responseTime}ms`);
    status = 'degraded';
  }
  
  // 检查错误率
  if (metrics.errorRate > errorRateThreshold) {
    issues.push(`错误率过高: ${metrics.errorRate}%`);
    status = 'degraded';
  }
  
  // 检查可用性
  if (metrics.availability < availabilityThreshold) {
    issues.push(`可用性过低: ${metrics.availability}%`);
    status = 'degraded';
  }
  
  // 如果有多个问题，标记为不健康
  if (issues.length > 1) {
    status = 'unhealthy';
  }
  
  return status;
};

/**
 * 过滤API规范
 */
export const filterAPISpecs = (
  specs: APISpec[],
  searchTerm: string,
  statusFilter?: APIHealthStatus
): APISpec[] => {
  return specs.filter(spec => {
    const matchesSearch = 
      spec.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      spec.description.toLowerCase().includes(searchTerm.toLowerCase()) ||
      spec.version.toLowerCase().includes(searchTerm.toLowerCase());
    
    const matchesStatus = statusFilter 
      ? spec.healthStatus === statusFilter 
      : true;
    
    return matchesSearch && matchesStatus;
  });
};

/**
 * 生成维护任务摘要
 */
export const generateMaintenanceTaskSummary = (task: MaintenanceTask): string => {
  const startTime = new Date(task.scheduledTime).toLocaleString();
  const duration = task.estimatedDuration 
    ? `${task.estimatedDuration}分钟` 
    : '未知时长';
  
  return `${task.title} - 计划于 ${startTime} 开始，预计耗时 ${duration}`;
};

/**
 * 验证API规范格式
 */
export const validateAPISpec = (spec: Partial<APISpec>): { isValid: boolean; errors: string[] } => {
  const errors: string[] = [];
  
  if (!spec.name) {
    errors.push('API名称不能为空');
  }
  
  if (!spec.version) {
    errors.push('API版本不能为空');
  }
  
  if (!spec.endpoints || spec.endpoints.length === 0) {
    errors.push('API必须至少包含一个端点');
  }
  
  // 验证每个端点
  if (spec.endpoints) {
    spec.endpoints.forEach((endpoint, index) => {
      if (!endpoint.path) {
        errors.push(`端点 ${index + 1}: 路径不能为空`);
      }
      
      if (!endpoint.method) {
        errors.push(`端点 ${index + 1}: HTTP方法不能为空`);
      }
    });
  }
  
  return {
    isValid: errors.length === 0,
    errors
  };
};

/**
 * 转换OpenAPI规范到内部格式
 */
export const convertOpenAPIToInternal = (openAPISpec: any): APISpec => {
  // 这里实现OpenAPI到内部格式的转换逻辑
  // 简化示例
  return {
    id: openAPISpec.info?.title || 'unknown',
    name: openAPISpec.info?.title || 'Unknown API',
    description: openAPISpec.info?.description || '',
    version: openAPISpec.info?.version || '1.0.0',
    basePath: openAPISpec.servers?.[0]?.url || '',
    endpoints: Object.entries(openAPISpec.paths || {}).flatMap(([path, methods]) => {
      return Object.entries(methods as any).map(([method, details]) => ({
        id: `${method}-${path}`,
        path,
        method: method.toUpperCase(),
        description: (details as any)?.summary || (details as any)?.description || '',
        parameters: (details as any)?.parameters || [],
        responses: (details as any)?.responses || {},
        security: (details as any)?.security || [],
        tags: (details as any)?.tags || []
      }));
    }),
    healthStatus: 'unknown',
    lastUpdated: new Date().toISOString()
  };
};

/**
 * 生成API文档搜索索引
 */
export const generateAPISearchIndex = (specs: APISpec[]): Record<string, string[]> => {
  const index: Record<string, string[]> = {};
  
  specs.forEach(spec => {
    // 添加API名称到索引
    const nameTerms = spec.name.toLowerCase().split(/\s+/);
    nameTerms.forEach(term => {
      if (!index[term]) index[term] = [];
      if (!index[term].includes(spec.id)) {
        index[term].push(spec.id);
      }
    });
    
    // 添加描述到索引
    const descTerms = spec.description.toLowerCase().split(/\s+/);
    descTerms.forEach(term => {
      if (!index[term]) index[term] = [];
      if (!index[term].includes(spec.id)) {
        index[term].push(spec.id);
      }
    });
    
    // 添加端点信息到索引
    spec.endpoints.forEach(endpoint => {
      const pathTerms = endpoint.path.toLowerCase().split(/\W+/).filter(t => t);
      pathTerms.forEach(term => {
        if (!index[term]) index[term] = [];
        if (!index[term].includes(spec.id)) {
          index[term].push(spec.id);
        }
      });
      
      if (endpoint.description) {
        const descTerms = endpoint.description.toLowerCase().split(/\s+/);
        descTerms.forEach(term => {
          if (!index[term]) index[term] = [];
          if (!index[term].includes(spec.id)) {
            index[term].push(spec.id);
          }
        });
      }
    });
  });
  
  return index;
};

/**
 * 搜索API
 */
export const searchAPIs = (
  specs: APISpec[], 
  searchTerm: string, 
  searchIndex: Record<string, string[]>
): APISpec[] => {
  if (!searchTerm.trim()) return specs;
  
  const terms = searchTerm.toLowerCase().split(/\s+/);
  const matchingIds = new Set<string>();
  
  terms.forEach(term => {
    const ids = searchIndex[term] || [];
    ids.forEach(id => matchingIds.add(id));
  });
  
  return specs.filter(spec => matchingIds.has(spec.id));
};