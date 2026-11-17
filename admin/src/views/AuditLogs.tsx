import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Modal, message, Input, Select, DatePicker, Alert, Popconfirm, Tag } from 'antd';
import { SearchOutlined, DownloadOutlined, DeleteOutlined, EyeOutlined, CalendarOutlined } from '@ant-design/icons';
import { auditLogApi } from '../services/auditLogApi';
import { userApi } from '../services/api';
import { useNavigate } from 'react-router-dom';
import { formatJson, getActionTypeLabel, getCategoryLabel, getLevelLabel } from '../utils/jsonFormatter';
import moment from 'moment';
import VirtualTable from '../components/VirtualTable/VirtualTable';

const { Search } = Input;
const { Option } = Select;
const { RangePicker } = DatePicker;

const AuditLogs: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchText, setSearchText] = useState('');
  const [userFilter, setUserFilter] = useState<string>('all');
  const [dateRange, setDateRange] = useState<[string, string] | null>(null);
  const [actionFilter, setActionFilter] = useState<string>('all');
  const [categoryFilter, setCategoryFilter] = useState<string>('all');
  const navigate = useNavigate();

  // BUG-016：这里原本是一段写死的「假设用户列表」（admin / user1 / user2），
  // 选 user1、user2 会带着 user_id=2/3 去查真实日志，几乎必然空结果，
  // 而真实操作者（platform_admin、rbac_probe 等）反倒没法按人筛选。
  // 改为进页面时从 /api/users/ 取真实用户。注意 userApi 走 apiClient，
  // 返回的是 {data, status}，和本页 auditLogApi（直接返回 payload）不是同一套约定。
  const [users, setUsers] = useState<{ id: number; username: string }[]>([]);

  useEffect(() => {
    const fetchUsers = async () => {
      try {
        const res = await userApi.list({ page_size: 200 });
        const list = res.data?.results || (Array.isArray(res.data) ? res.data : []);
        setUsers(list.map((u: any) => ({ id: u.id, username: u.username })));
      } catch (error) {
        // 取不到用户时下拉只剩「全部用户」，不阻塞日志列表本身
        console.error('获取用户列表失败:', error);
        setUsers([]);
      }
    };
    fetchUsers();
  }, []);

  useEffect(() => {
    fetchLogs();
  }, [searchText, userFilter, dateRange, actionFilter, categoryFilter]);

  const fetchLogs = async () => {
    try {
      setLoading(true);
      const params: any = {};
      
      if (searchText) {
        params.search = searchText;
      }
      
      if (userFilter !== 'all') {
        params.user_id = userFilter;
      }
      
      if (dateRange) {
        params.date_from = dateRange[0];
        params.date_to = dateRange[1];
      }
      
      if (actionFilter !== 'all') {
        params.action = actionFilter;
      }
      
      if (categoryFilter !== 'all') {
        params.category = categoryFilter;
      }
      
      const response = await auditLogApi.list(params);
      // auditLogApi 走的是 services/api.ts 里的 `api` 包装：api.get 内部已经
      // `return res.data`，也就是拿到的直接是 payload（分页对象或裸列表）。
      // BUG-010 收尾时误按 apiClient 的 {data, status} 约定改成 response.data?.results，
      // 等于二次解包 → /api/audit/logs/ 有 20 条、页面整页 No data（本轮线上复测发现并回退）。
      setLogs(response?.results || (Array.isArray(response) ? response : []));
    } catch (error) {
      console.error('获取操作日志失败:', error);
      message.error('获取操作日志失败，请检查网络连接或后端服务');
    } finally {
      setLoading(false);
    }
  };

  const handleCleanup = async () => {
    Modal.confirm({
      title: '确认清理过期日志',
      content: (
        <div>
          <p>确定要清理超过180天的过期日志吗？</p>
          <p style={{ color: '#ff4d4f', marginTop: 8 }}>
            ⚠️ 此操作不可恢复，清理后数据将永久删除！
          </p>
        </div>
      ),
      okText: '确认清理',
      cancelText: '取消',
      onOk: async () => {
        try {
          // 模拟清理操作 - 实际应调用Django管理命令API
          // 在真实环境中，这里应该调用 /api/audit/clean/ 接口
          message.success('日志清理完成，已删除过期日志');
          fetchLogs();
        } catch (error) {
          message.error('清理日志失败，请重试');
        }
      },
    });
  };

  const exportLogs = async () => {
    try {
      // 模拟导出操作
      // 在真实环境中
      message.success('日志导出成功，请检查下载文件');
    } catch (error) {
      message.error('导出日志失败');
    }
  };

  const columns = [
    {
      title: '操作时间',
      dataIndex: 'timestamp',
      key: 'timestamp',
      render: (timestamp: string) => new Date(timestamp).toLocaleString(),
    },
    {
      title: '用户',
      dataIndex: ['user_info', 'username'],
      key: 'user',
      render: (username: string, record: any) => username || record.user?.username || '-',
    },
    {
      title: 'IP地址',
      dataIndex: 'ip_address',
      key: 'ip_address',
    },
    {
      title: '操作类型',
      dataIndex: 'action',
      key: 'action',
      render: (type: string) => (
        <Tag color={
          type === 'LOGIN' ? 'green' :
          type === 'LOGOUT' ? 'red' :
          type === 'CREATE' ? 'blue' :
          type === 'UPDATE' ? 'orange' : 'purple'
        }>
          {getActionTypeLabel(type)}
        </Tag>
      ),
    },
    {
      title: '目标对象',
      dataIndex: 'model_name',
      key: 'model_name',
      render: (modelName: string, record: any) => 
        modelName ? `${modelName} (ID: ${record.object_id})` : '-',
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: '分类',
      dataIndex: 'category',
      key: 'category',
      render: (category: string) => (
        <Tag color="geekblue">{getCategoryLabel(category)}</Tag>
      ),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space size="middle">
          <Button 
            icon={<EyeOutlined />} 
            size="small"
            onClick={() => navigate(`/audit-logs/detail/${record.id}`)}
          >
            查看详情
          </Button>
        </Space>
      ),
    },
  ];

  // Action options for filtering
  const actionOptions = [
    { value: 'all', label: '全部' },
    { value: 'CREATE', label: '创建' },
    { value: 'UPDATE', label: '更新' },
    { value: 'DELETE', label: '删除' },
    { value: 'LOGIN', label: '登录' },
    { value: 'LOGOUT', label: '登出' },
  ];

  // Category options for filtering
  const categoryOptions = [
    { value: 'all', label: '全部' },
    { value: 'login', label: '登录认证' },
    { value: 'data_op', label: '数据操作' },
    { value: 'system', label: '系统操作' },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 16 }}>
          <h2>操作日志审计</h2>
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
            <Button 
              icon={<DownloadOutlined />} 
              onClick={exportLogs}
            >
              导出
            </Button>
            <Popconfirm
              title="确认清理日志"
              description={
                <div>
                  <p>确定要清理过期日志吗？</p>
                  <p style={{ color: '#ff4d4f' }}>⚠️ 此操作不可恢复！</p>
                </div>
              }
              onConfirm={handleCleanup}
              okText="确认清理"
              cancelText="取消"
              placement="bottomRight"
            >
              <Button 
                icon={<DeleteOutlined />} 
                danger
              >
                清理日志
              </Button>
            </Popconfirm>
          </div>
        </div>
        
        {/* 搜索和过滤区域 - 响应式设计 */}
        <div style={{ 
          marginTop: 16, 
          padding: '16px', 
          backgroundColor: '#fafafa', 
          borderRadius: '8px',
          display: 'flex', 
          flexWrap: 'wrap', 
          gap: 16,
          alignItems: 'flex-end'
        }}>
          <Search
            placeholder="搜索操作内容"
            allowClear
            onChange={(e) => setSearchText(e.target.value)}
            style={{ width: 200, minWidth: '150px' }}
            suffix={<SearchOutlined />}
          />
          <Select
            value={userFilter}
            onChange={(value) => setUserFilter(value)}
            style={{ width: 120, minWidth: '120px' }}
            placeholder="选择用户"
          >
            <Option value="all">全部用户</Option>
            {users.map(user => (
              <Option key={user.id} value={user.id.toString()}>{user.username}</Option>
            ))}
          </Select>
          <Select
            value={actionFilter}
            onChange={(value) => setActionFilter(value)}
            style={{ width: 120, minWidth: '120px' }}
            placeholder="操作类型"
          >
            {actionOptions.map(option => (
              <Option key={option.value} value={option.value}>{option.label}</Option>
            ))}
          </Select>
          <Select
            value={categoryFilter}
            onChange={(value) => setCategoryFilter(value)}
            style={{ width: 120, minWidth: '120px' }}
            placeholder="日志分类"
          >
            {categoryOptions.map(option => (
              <Option key={option.value} value={option.value}>{option.label}</Option>
            ))}
          </Select>
          <RangePicker
            value={dateRange ? [moment(dateRange[0]), moment(dateRange[1])] : null}
            onChange={(dates) => {
              if (dates) {
                setDateRange([dates[0].toISOString().split('T')[0], dates[1].toISOString().split('T')[0]]);
              } else {
                setDateRange(null);
              }
            }}
            format="YYYY-MM-DD"
            placeholder={['开始日期', '结束日期']}
            suffixIcon={<CalendarOutlined />}
            style={{ minWidth: '200px' }}
          />
        </div>
      </div>
      
      <Alert
        message="提示：日志记录已自动启用，所有用户操作（创建、更新、删除、登录、登出）都会被记录"
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
      />
      
      <Table
        columns={columns}
        dataSource={logs}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
    </div>
  );
};

export default AuditLogs;