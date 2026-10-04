import React, { useState, useEffect } from 'react';
import { Card, Descriptions, Typography, Alert, Button, Divider, Tag, message, Space } from 'antd';
import { useParams, useNavigate } from 'react-router-dom';
import { auditLogApi } from '../services/auditLogApi';
import { EyeOutlined, UserOutlined, ClockCircleOutlined, EnvironmentOutlined, FileTextOutlined } from '@ant-design/icons';
import { formatJson, getActionTypeLabel, getCategoryLabel, getLevelLabel } from '../utils/jsonFormatter';

const { Title, Text, Paragraph } = Typography;

const AuditLogDetail: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [log, setLog] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    const fetchLog = async () => {
      try {
        setLoading(true);
        const response = await auditLogApi.detail(parseInt(id!));
        setLog(response);
      } catch (error) {
        console.error('获取日志详情失败:', error);
        message.error('获取日志详情失败');
      } finally {
        setLoading(false);
      }
    };

    if (id) {
      fetchLog();
    }
  }, [id]);

  if (loading) {
    return (
      <Card title="加载中...">
        <div style={{ textAlign: 'center', padding: 40 }}>
          <div className="ant-spin-dot">
            <div className="ant-spin-dot-item ant-spin-dot-item-1"></div>
            <div className="ant-spin-dot-item ant-spin-dot-item-2"></div>
            <div className="ant-spin-dot-item ant-spin-dot-item-3"></div>
            <div className="ant-spin-dot-item ant-spin-dot-item-4"></div>
          </div>
        </div>
      </Card>
    );
  }

  if (!log) {
    return (
      <Card title="日志不存在">
        <Alert 
          message="未找到指定的操作日志" 
          type="error" 
          showIcon
        />
        <div style={{ marginTop: 16 }}>
          <Button onClick={() => navigate('/audit-logs')}>返回日志列表</Button>
        </div>
      </Card>
    );
  }

  const renderJsonData = (data: any) => {
    if (!data) return <Text code>无变更数据</Text>;
    
    try {
      // Format JSON for display
      const formatted = formatJson(data, 2);
      return (
        <pre style={{
          backgroundColor: '#f5f5f5',
          padding: '12px',
          borderRadius: '6px',
          overflowX: 'auto',
          fontFamily: 'Consolas, Monaco, "Andale Mono", "Ubuntu Mono", monospace',
          fontSize: '14px',
          lineHeight: '1.5'
        }}>
          {formatted}
        </pre>
      );
    } catch (e) {
      return <Text code>{String(data)}</Text>;
    }
  };

  return (
    <Card title="操作日志详情">
      <div style={{ marginBottom: 24 }}>
        <Title level={3} style={{ margin: 0 }}>
          <Space>
            <Tag color={log.action === 'LOGIN' ? 'green' : 
                   log.action === 'LOGOUT' ? 'red' : 
                   log.action === 'CREATE' ? 'blue' : 
                   log.action === 'UPDATE' ? 'orange' : 'purple'}>
              {getActionTypeLabel(log.action)}
            </Tag>
            <span>{log.description}</span>
          </Space>
        </Title>
        <Paragraph type="secondary" style={{ marginTop: 8 }}>
          <ClockCircleOutlined /> {new Date(log.timestamp).toLocaleString('zh-CN')} • 
          <UserOutlined /> {log.user_info?.username || log.user?.username || '系统'} • 
          <EnvironmentOutlined /> {log.ip_address}
        </Paragraph>
      </div>

      <Divider orientation="left">基本信息</Divider>
      <Descriptions column={2} bordered size="small" style={{ marginBottom: 24 }}>
        <Descriptions.Item label="操作时间" span={2}>
          {new Date(log.timestamp).toLocaleString('zh-CN')}
        </Descriptions.Item>
        <Descriptions.Item label="操作用户" span={2}>
          {log.user_info?.username || log.user?.username || '系统'}
        </Descriptions.Item>
        <Descriptions.Item label="IP地址">
          <Text copyable>{log.ip_address}</Text>
        </Descriptions.Item>
        <Descriptions.Item label="用户代理" span={2}>
          <Text copyable style={{ fontSize: '12px' }}>{log.user_agent}</Text>
        </Descriptions.Item>
        <Descriptions.Item label="操作类型">
          <Tag>{getActionTypeLabel(log.action)}</Tag>
        </Descriptions.Item>
        <Descriptions.Item label="日志分类">
          <Tag color="geekblue">{getCategoryLabel(log.category)}</Tag>
        </Descriptions.Item>
        <Descriptions.Item label="日志级别">
          <Tag color={log.level === 'INFO' ? 'cyan' : 
                    log.level === 'WARNING' ? 'orange' : 'purple'}>
            {getLevelLabel(log.level)}
          </Tag>
        </Descriptions.Item>
        <Descriptions.Item label="操作对象" span={2}>
          {log.model_name ? (
            <Text>
              {log.model_name} (ID: {log.object_id})
            </Text>
          ) : (
            <Text type="secondary">无</Text>
          )}
        </Descriptions.Item>
      </Descriptions>

      <Divider orientation="left">操作描述</Divider>
      <Paragraph style={{ whiteSpace: 'pre-wrap' }}>
        {log.description}
      </Paragraph>

      <Divider orientation="left">变更数据</Divider>
      <div style={{ padding: '12px', backgroundColor: '#fafafa', borderRadius: '6px' }}>
        {renderJsonData(log.changes)}
      </div>

      <Divider orientation="left">系统信息</Divider>
      <Descriptions column={2} bordered size="small">
        <Descriptions.Item label="记录ID" span={2}>
          {log.id}
        </Descriptions.Item>
        <Descriptions.Item label="创建时间">
          {new Date(log.timestamp).toLocaleString('zh-CN')}
        </Descriptions.Item>
        <Descriptions.Item label="数据版本">
          v1.0
        </Descriptions.Item>
      </Descriptions>

      <div style={{ marginTop: 24, textAlign: 'right' }}>
        <Button onClick={() => navigate('/audit-logs')}>
          返回列表
        </Button>
      </div>
    </Card>
  );
};

export default AuditLogDetail;