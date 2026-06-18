import { APIEndpoint, APISpec, MaintenanceTask, SystemHealth, AlertConfig } from '../types/apiManagementTypes';

// Mock data for development
const mockEndpoints: APIEndpoint[] = [
  {
    id: '1',
    name: 'User API',
    url: '/api/users',
    method: 'GET',
    status: 'healthy',
    responseTime: 45,
    lastChecked: new Date().toISOString(),
    errorRate: 0.02,
    callsPerMinute: 120
  },
  {
    id: '2',
    name: 'Product API',
    url: '/api/products',
    method: 'GET',
    status: 'degraded',
    responseTime: 320,
    lastChecked: new Date().toISOString(),
    errorRate: 0.08,
    callsPerMinute: 85
  },
  {
    id: '3',
    name: 'Order API',
    url: '/api/orders',
    method: 'POST',
    status: 'healthy',
    responseTime: 67,
    lastChecked: new Date().toISOString(),
    errorRate: 0.01,
    callsPerMinute: 45
  }
];

const mockSpecs: APISpec[] = [
  {
    id: '1',
    name: 'User Management API',
    version: 'v1.2.0',
    description: 'API for managing user accounts and profiles',
    endpoints: ['/api/users', '/api/users/{id}', '/api/users/search'],
    lastUpdated: new Date().toISOString(),
    format: 'OpenAPI 3.0'
  },
  {
    id: '2',
    name: 'Product Catalog API',
    version: 'v2.1.0',
    description: 'API for product catalog management',
    endpoints: ['/api/products', '/api/products/{id}', '/api/categories'],
    lastUpdated: new Date().toISOString(),
    format: 'OpenAPI 3.0'
  }
];

const mockSystemHealth: SystemHealth = {
  overallStatus: 'healthy',
  cpuUsage: 45.2,
  memoryUsage: 62.8,
  diskUsage: 38.5,
  networkLatency: 12.3,
  uptime: '15 days, 7 hours',
  services: [
    { name: 'Database', status: 'healthy', responseTime: 8.2 },
    { name: 'Cache', status: 'healthy', responseTime: 2.1 },
    { name: 'Message Queue', status: 'degraded', responseTime: 45.7 },
    { name: 'Authentication Service', status: 'healthy', responseTime: 15.3 }
  ],
  lastUpdated: new Date().toISOString()
};

const mockMaintenanceTasks: MaintenanceTask[] = [
  {
    id: '1',
    title: 'Database Optimization',
    description: 'Run database optimization scripts to improve query performance',
    scheduledTime: new Date(Date.now() + 86400000).toISOString(), // Tomorrow
    status: 'pending',
    priority: 'medium',
    assignedTo: 'System Admin',
    estimatedDuration: '2 hours',
    requiresApproval: true,
    approvalStatus: 'pending'
  },
  {
    id: '2',
    title: 'Security Patch Update',
    description: 'Apply latest security patches to all system components',
    scheduledTime: new Date(Date.now() + 172800000).toISOString(), // In 2 days
    status: 'approved',
    priority: 'high',
    assignedTo: 'Security Team',
    estimatedDuration: '4 hours',
    requiresApproval: true,
    approvalStatus: 'approved'
  }
];

const mockAlertConfigs: AlertConfig[] = [
  {
    id: '1',
    name: 'High Error Rate',
    condition: 'errorRate > 0.05',
    threshold: 0.05,
    notificationChannels: ['email', 'slack'],
    recipients: ['admin@example.com', 'dev-team'],
    enabled: true
  },
  {
    id: '2',
    name: 'Slow Response Time',
    condition: 'responseTime > 500',
    threshold: 500,
    notificationChannels: ['email', 'pagerduty'],
    recipients: ['oncall@example.com'],
    enabled: true
  }
];

// API Management Service
class APIManagementService {
  // Get all API endpoints
  async getEndpoints(): Promise<APIEndpoint[]> {
    // In a real implementation, this would call the backend API
    return new Promise(resolve => setTimeout(() => resolve(mockEndpoints), 500));
  }

  // Get endpoint by ID
  async getEndpoint(id: string): Promise<APIEndpoint | null> {
    const endpoints = await this.getEndpoints();
    return endpoints.find(endpoint => endpoint.id === id) || null;
  }

  // Update endpoint status
  async updateEndpointStatus(id: string, status: string): Promise<boolean> {
    // In a real implementation, this would call the backend API
    console.log(`Updating endpoint ${id} status to ${status}`);
    return new Promise(resolve => setTimeout(() => resolve(true), 300));
  }

  // Get all API specifications
  async getAPISpecs(): Promise<APISpec[]> {
    // In a real implementation, this would call the backend API
    return new Promise(resolve => setTimeout(() => resolve(mockSpecs), 500));
  }

  // Get API spec by ID
  async getAPISpec(id: string): Promise<APISpec | null> {
    const specs = await this.getAPISpecs();
    return specs.find(spec => spec.id === id) || null;
  }

  // Create or update API spec
  async saveAPISpec(spec: APISpec): Promise<APISpec> {
    // In a real implementation, this would call the backend API
    console.log('Saving API spec:', spec);
    return new Promise(resolve => setTimeout(() => resolve({ ...spec, id: spec.id || 'new-id' }), 300));
  }

  // Delete API spec
  async deleteAPISpec(id: string): Promise<boolean> {
    // In a real implementation, this would call the backend API
    console.log('Deleting API spec:', id);
    return new Promise(resolve => setTimeout(() => resolve(true), 300));
  }

  // Get system health status
  async getSystemHealth(): Promise<SystemHealth> {
    // In a real implementation, this would call the backend API
    return new Promise(resolve => setTimeout(() => resolve(mockSystemHealth), 500));
  }

  // Get maintenance tasks
  async getMaintenanceTasks(): Promise<MaintenanceTask[]> {
    // In a real implementation, this would call the backend API
    return new Promise(resolve => setTimeout(() => resolve(mockMaintenanceTasks), 500));
  }

  // Create maintenance task
  async createMaintenanceTask(task: Omit<MaintenanceTask, 'id'>): Promise<MaintenanceTask> {
    // In a real implementation, this would call the backend API
    const newTask = {
      ...task,
      id: `task-${Date.now()}`,
      status: 'pending',
      approvalStatus: task.requiresApproval ? 'pending' : 'approved'
    };
    console.log('Creating maintenance task:', newTask);
    return new Promise(resolve => setTimeout(() => resolve(newTask), 300));
  }

  // Update maintenance task
  async updateMaintenanceTask(id: string, updates: Partial<MaintenanceTask>): Promise<MaintenanceTask | null> {
    // In a real implementation, this would call the backend API
    console.log('Updating maintenance task:', id, updates);
    const tasks = await this.getMaintenanceTasks();
    const task = tasks.find(t => t.id === id);
    if (task) {
      const updatedTask = { ...task, ...updates };
      return new Promise(resolve => setTimeout(() => resolve(updatedTask), 300));
    }
    return null;
  }

  // Get alert configurations
  async getAlertConfigs(): Promise<AlertConfig[]> {
    // In a real implementation, this would call the backend API
    return new Promise(resolve => setTimeout(() => resolve(mockAlertConfigs), 500));
  }

  // Create or update alert configuration
  async saveAlertConfig(config: AlertConfig): Promise<AlertConfig> {
    // In a real implementation, this would call the backend API
    console.log('Saving alert config:', config);
    return new Promise(resolve => setTimeout(() => resolve({ ...config, id: config.id || 'new-id' }), 300));
  }

  // Delete alert configuration
  async deleteAlertConfig(id: string): Promise<boolean> {
    // In a real implementation, this would call the backend API
    console.log('Deleting alert config:', id);
    return new Promise(resolve => setTimeout(() => resolve(true), 300));
  }

  // Search API documentation
  async searchAPIDocs(query: string): Promise<any[]> {
    // In a real implementation, this would call the backend API
    const results = [
      { title: 'User API Documentation', content: 'Documentation for user management endpoints', url: '/docs/users' },
      { title: 'Product API Documentation', content: 'Documentation for product catalog endpoints', url: '/docs/products' },
      { title: 'Authentication API', content: 'Documentation for authentication endpoints', url: '/docs/auth' }
    ].filter(item => 
      item.title.toLowerCase().includes(query.toLowerCase()) || 
      item.content.toLowerCase().includes(query.toLowerCase())
    );
    return new Promise(resolve => setTimeout(() => resolve(results), 500));
  }

  // Get API usage statistics
  async getAPIUsageStats(): Promise<any> {
    // In a real implementation, this would call the backend API
    const stats = {
      totalCalls: 15000,
      averageResponseTime: 85.3,
      errorRate: 0.03,
      topEndpoints: [
        { endpoint: '/api/users', calls: 5200 },
        { endpoint: '/api/products', calls: 4100 },
        { endpoint: '/api/orders', calls: 3200 }
      ],
      hourlyData: Array.from({ length: 24 }, (_, i) => ({
        hour: i,
        calls: Math.floor(Math.random() * 1000) + 500
      }))
    };
    return new Promise(resolve => setTimeout(() => resolve(stats), 500));
  }
}

export default new APIManagementService();