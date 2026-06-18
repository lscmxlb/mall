import React, { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Table, Tabs, Space, Button, Input, Select, DatePicker } from 'antd';
import { SearchOutlined, ReloadOutlined, FilterOutlined } from '@ant-design/icons';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { getAPIStats, getAPITraffic, getAPIErrors, getAPIEndpoints } from '../../services/apiService';

const { TabPane } = Tabs;
const { RangePicker } = DatePicker;

interface APIStat {
  totalRequests: number;
  avgResponseTime: number;
  errorRate: number;
  uptime: number;
}

interface APITrafficData {
  time: string;
  requests: number;
}

interface APIErrorData {
  endpoint: string;
  errorCount: number;
  lastError: string;
}

interface APIEndpoint {
  id: string;
  name: string;
  path: string;
  method: string;
  status: 'active' | 'inactive' | 'deprecated';
  lastAccessed: string;
}

const APIDashboard: React.FC = () => {
  const [stats, setStats] = useState<APIStat>({
    totalRequests: 0,
    avgResponseTime: 0,
    errorRate: 0,
    uptime: 0
  });
  const [trafficData, setTrafficData] = useState<APITrafficData[]>([]);
  const [errorData, setErrorData] = useState<APIErrorData[]>([]);
  const [endpoints, setEndpoints] = useState<APIEndpoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [dateRange, setDateRange] = useState<[string, string]>(['', '']);
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    fetchData();
  }, [dateRange]);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [statsData, trafficData, errorData, endpointsData] = await Promise.all([
        getAPIStats(dateRange),
        getAPITraffic(dateRange),
        getAPIErrors(dateRange),
        getAPIEndpoints()
      ]);
      
      setStats(statsData);
      setTrafficData(trafficData);
      setErrorData(errorData);
      setEndpoints(endpointsData);
    } catch (error) {
      console.error('Failed to fetch API dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleDateRangeChange = (dates: any, dateStrings: [string, string]) => {
    setDateRange(dateStrings);
  };

  const filteredEndpoints = endpoints.filter(endpoint => 
    endpoint.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    endpoint.path.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const columns = [
    {
      title: 'Endpoint',
      dataIndex: 'name',
      key: 'name',
    },
    {
      title: 'Path',
      dataIndex: 'path',
      key: 'path',
    },
    {
      title: 'Method',
      dataIndex: 'method',
      key: 'method',
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => {
        const statusMap: Record<string, string> = {
          active: 'success',
          inactive: 'warning',
          deprecated: 'error'
        };
        return <span style={{ color: statusMap[status] }}>{status}</span>;
      }
    },
    {
      title: 'Last Accessed',
      dataIndex: 'lastAccessed',
      key: 'lastAccessed',
    }
  ];

  return (
    <div className="api-dashboard">
      <Row gutter={[16, 16]} style={{ marginBottom: '16px' }}>
        <Col span={24}>
          <Space>
            <Input
              placeholder="Search endpoints..."
              prefix={<SearchOutlined />}
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              style={{ width: 300 }}
            />
            <RangePicker onChange={handleDateRangeChange} />
            <Button icon={<ReloadOutlined />} onClick={fetchData}>Refresh</Button>
          </Space>
        </Col>
      </Row>
      
      <Row gutter={[16, 16]} style={{ marginBottom: '16px' }}>
        <Col span={6}>
          <Card>
            <Statistic title="Total Requests" value={stats.totalRequests} loading={loading} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="Avg Response Time (ms)" value={stats.avgResponseTime} loading={loading} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="Error Rate (%)" value={stats.errorRate} loading={loading} />
          </Card>
        </Col>
        <Col span={6}>
          <Card>
            <Statistic title="Uptime (%)" value={stats.uptime} loading={loading} />
          </Card>
        </Col>
      </Row>
      
      <Tabs defaultActiveKey="1">
        <TabPane tab="Traffic Overview" key="1">
          <Card>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={trafficData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="time" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="requests" stroke="#8884d8" activeDot={{ r: 8 }} />
              </LineChart>
            </ResponsiveContainer>
          </Card>
        </TabPane>
        <TabPane tab="Error Analysis" key="2">
          <Card>
            <Table
              columns={columns}
              dataSource={errorData}
              rowKey="endpoint"
              loading={loading}
            />
          </Card>
        </TabPane>
        <TabPane tab="Endpoints" key="3">
          <Card>
            <Table
              columns={columns}
              dataSource={filteredEndpoints}
              rowKey="id"
              loading={loading}
            />
          </Card>
        </TabPane>
      </Tabs>
    </div>
  );
};

export default APIDashboard;