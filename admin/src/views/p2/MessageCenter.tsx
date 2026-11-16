import React, { useState, useEffect } from 'react';
import { Table, Tag, Input, Button, message, Popconfirm } from 'antd';
import { interactionApi } from '../../services/api';

const MessageCenter: React.FC = () => {
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [unread, setUnread] = useState(0);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [typeFilter, setTypeFilter] = useState<string>();

  const fetchData = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (typeFilter) params.type = typeFilter;
      const res = await interactionApi.listMessages(params);
      setMessages(res.data?.results || []);
      setUnread(res.data?.unread || 0);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e) {
      message.error('加载消息失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleMarkRead = async (id: number) => {
    try {
      await interactionApi.markReadMessage({ message_ids: [id] });
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const handleClear = async () => {
    try {
      await interactionApi.clearMessages();
      message.success('消息已清空');
      fetchData();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const typeColor: Record<string, string> = { system: 'blue', order: 'green', aftersale: 'orange', promotion: 'purple', personal: 'default' };

  const columns = [
    { title: '类型', dataIndex: 'type_display', key: 'type_display', width: 100, render: (v: string, r: any) => <Tag color={typeColor[r.type]}>{v}</Tag> },
    { title: '标题', dataIndex: 'title', key: 'title' },
    { title: '内容', dataIndex: 'content', key: 'content', ellipsis: true },
    { title: '状态', dataIndex: 'is_read', key: 'is_read', width: 80, render: (v: boolean) => <Tag color={v ? 'default' : 'red'}>{v ? '已读' : '未读'}</Tag> },
    { title: '时间', dataIndex: 'created_at', key: 'created_at', width: 170 },
    {
      title: '操作', key: 'action', width: 150,
      render: (_: any, record: any) => !record.is_read ? (
        <Button type="link" onClick={() => handleMarkRead(record.id)}>标记已读</Button>
      ) : null,
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>消息中心 <Tag color="red">{unread} 条未读</Tag></h2>
        <Popconfirm title="确认清空所有消息?" onConfirm={handleClear}>
          <Button danger>清空消息</Button>
        </Popconfirm>
      </div>
      <Table columns={columns} dataSource={messages} rowKey="id" loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: fetchData }}
        rowClassName={(r: any) => !r.is_read ? 'font-bold' : ''} />
    </div>
  );
};

export default MessageCenter;
