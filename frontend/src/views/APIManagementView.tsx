import React, { useState, useEffect } from 'react';
import { Card, Tabs, Row, Col, Statistic, Alert, message } from 'antd';
import {
  APIDashboard,
  APISpecManager,
  EndpointMonitor,
  SystemHealthPanel,
  MaintenanceScheduler
} from '../components/api-management';
import { 
  getAPIStats, 
  getSystemHealth, 
  getMaintenanceTasks 
} from '../services';

const { TabPane } = Tabs;

const APIManagementView: React.FC = () => {
  const [apiStats, setApiStats] = useState<any>(null);
  const [systemHealth, setSystemHealth] = useState<any>(null);
  const [maintenanceTasks, setMaintenanceTasks] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const [stats, health, tasks] = await Promise.all([
          getAPIStats(),
          getSystemHealth(),
          getMaintenanceTasks()
        ]);
        
        setApiStats(stats);
        setSystemHealth(health);
        setMaintenanceTasks(tasks);
      } catch (error) {
        message.error('Failed to load API management data');
        console.error(error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
    
    // Set up polling for real-time updates
    const interval = setInterval(fetchData, 30000); // Refresh every 30 seconds
    
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="api-management-view">
      <h1>API Management & System Maintenance</h1>
      
      {/* Summary Statistics */}
      {!loading && (
        <Row gutter={16} style={{ marginBottom: '24px' }}>
          <Col span={6}>
            <Card>
              <Statistic 
                title="Total API Endpoints" 
                value={apiStats?.totalEndpoints || 0} 
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic 
                title="Active Requests" 
                value={apiStats?.activeRequests || 0} 
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic 
                title="System Health" 
                value={systemHealth?.status === 'healthy' ? 'Good' : 'Warning'} 
                status={systemHealth?.status === 'healthy' ? 'success' : 'warning'}
              />
            </Card>
          </Col>
          <Col span={6}>
            <Card>
              <Statistic 
                title="Pending Tasks" 
                value={maintenanceTasks?.filter(t => t.status === 'pending').length || 0} 
              />
            </Card>
          </Col>
        </Row>
      )}
      
      {/* Warning if system health is critical */}
      {systemHealth?.status === 'critical' && (
        <Alert 
          message="Critical System Issue Detected" 
          description="Immediate attention required for system stability."
          type="error"
          showIcon
          style={{ marginBottom: '24px' }}
        />
      )}
      
      {/* Main Content Tabs */}
      <Tabs defaultActiveKey="1">
        <TabPane tab="API Dashboard" key="1">
          <APIDashboard loading={loading} />
        </TabPane>
        <TabPane tab="API Specifications" key="2">
          <APISpecManager />
        </TabPane>
        <TabPane tab="Endpoint Monitoring" key="3">
          <EndpointMonitor />
        </TabPane>
        <TabPane tab="System Health" key="4">
          <SystemHealthPanel loading={loading} />
        </TabPane>
        <TabPane tab="Maintenance Scheduler" key="5">
          <MaintenanceScheduler />
        </TabPane>
      </Tabs>
    </div>
  );
};

export default APIManagementView;