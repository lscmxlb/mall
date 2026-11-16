import React, { useState, useEffect } from 'react';
import { Table, Tabs, Tag, Descriptions, Select, message } from 'antd';
import { notificationApi } from '../../services/api';

const { Option } = Select;

const NotificationLogs: React.FC = () => {
  const [smsLogs, setSmsLogs] = useState<any[]>([]);
  const [emailLogs, setEmailLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [smsCount, setSmsCount] = useState(0);
  const [emailCount, setEmailCount] = useState(0);
  const [smsPage, setSmsPage] = useState(1);
  const [emailPage, setEmailPage] = useState(1);
  const [smsFilter, setSmsFilter] = useState<string | undefined>();
  const [emailFilter, setEmailFilter] = useState<string | undefined>();

  const fetchSms = async (page = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page, page_size: 20 };
      if (smsFilter) params.status = smsFilter;
      const res = await notificationApi.listSms(params);
      setSmsLogs(res.data?.results || []);
      setSmsCount(res.data?.count || 0);
      setSmsPage(page);
    } catch (e) {
      message.error('加载短信日志失败');
    }
    setLoading(false);
  };

  const fetchEmail = async (page = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page, page_size: 20 };
      if (emailFilter) params.status = emailFilter;
      const res = await notificationApi.listEmail(params);
      setEmailLogs(res.data?.results || []);
      setEmailCount(res.data?.count || 0);
      setEmailPage(page);
    } catch (e) {
      message.error('加载邮件日志失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchSms(); fetchEmail(); }, []);

  const statusColor: Record<string, string> = { pending: 'orange', success: 'green', failed: 'red' };

  const smsColumns = [
    { title: '手机号', dataIndex: 'phone', key: 'phone' },
    { title: '模板', dataIndex: 'template', key: 'template', render: (v: string, r: any) => r.template_display || v },
    { title: '内容', dataIndex: 'content', key: 'content', ellipsis: true },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColor[v]}>{v}</Tag> },
    { title: '服务商', dataIndex: 'provider', key: 'provider', render: (v: string) => v || '-' },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  const emailColumns = [
    { title: '收件人', dataIndex: 'to_email', key: 'to_email' },
    { title: '主题', dataIndex: 'subject', key: 'subject', ellipsis: true },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={statusColor[v]}>{v}</Tag> },
    { title: '服务商', dataIndex: 'provider', key: 'provider', render: (v: string) => v || '-' },
    { title: '创建时间', dataIndex: 'created_at', key: 'created_at' },
  ];

  return (
    <div>
      <h2>通知日志</h2>
      <Tabs
        items={[
          {
            key: 'sms',
            label: '短信日志',
            children: (
              <div>
                <div style={{ marginBottom: 16 }}>
                  状态筛选: <Select style={{ width: 120 }} value={smsFilter} onChange={setSmsFilter} onBlur={() => fetchSms(1)} allowClear>
                    <Option value="pending">待发送</Option>
                    <Option value="success">成功</Option>
                    <Option value="failed">失败</Option>
                  </Select>
                </div>
                <Table columns={smsColumns} dataSource={smsLogs} rowKey="id" loading={loading}
                  pagination={{ current: smsPage, pageSize: 20, total: smsCount, onChange: fetchSms }} />
              </div>
            ),
          },
          {
            key: 'email',
            label: '邮件日志',
            children: (
              <div>
                <div style={{ marginBottom: 16 }}>
                  状态筛选: <Select style={{ width: 120 }} value={emailFilter} onChange={setEmailFilter} onBlur={() => fetchEmail(1)} allowClear>
                    <Option value="pending">待发送</Option>
                    <Option value="success">成功</Option>
                    <Option value="failed">失败</Option>
                  </Select>
                </div>
                <Table columns={emailColumns} dataSource={emailLogs} rowKey="id" loading={loading}
                  pagination={{ current: emailPage, pageSize: 20, total: emailCount, onChange: fetchEmail }} />
              </div>
            ),
          },
        ]}
      />
    </div>
  );
};

export default NotificationLogs;
