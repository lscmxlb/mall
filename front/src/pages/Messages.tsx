import { useState, useEffect } from 'react';
import { List, Loading, Badge } from 'antd-mobile';
import { useNavigate } from 'react-router-dom';
import { userApi, type Message } from '../api/user';
import EmptyState from '../components/EmptyState';

const typeIcons: Record<string, string> = {
  system: '📢',
  order: '📦',
  aftersale: '🔄',
  promotion: '🎁',
  personal: '👤',
};

export default function MessagesPage() {
  const navigate = useNavigate();
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    userApi.getMessages({ page: 1, page_size: 50 })
      .then((res) => {
        setMessages(res.results || []);
        setLoading(false);
      })
      .catch(() => setLoading(false));
  }, []);

  const handleRead = async (id: number) => {
    try {
      await userApi.getMessage(id);
      // Mark as read
      setMessages((prev) =>
        prev.map((m) => (m.id === id ? { ...m, is_read: true } : m)),
      );
    } catch {}
  };

  return (
    <div className="h5-page h5-messages">
      <div className="h5-detail-header">
        <span onClick={() => navigate(-1)} style={{ fontSize: 20, cursor: 'pointer' }}>←</span>
        <span>消息中心</span>
        <div style={{ width: 20 }} />
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Loading /></div>
      ) : messages.length === 0 ? (
        <EmptyState description="暂无消息" />
      ) : (
        <List>
          {messages.map((msg) => (
            <List.Item
              key={msg.id}
              prefix={
                <Badge content={!msg.is_read ? Badge.dot : null}>
                  <span style={{ fontSize: 24 }}>
                    {typeIcons[msg.type] || '💬'}
                  </span>
                </Badge>
              }
              description={new Date(msg.created_at).toLocaleString('zh-CN')}
              onClick={() => handleRead(msg.id)}
              arrow
            >
              <span style={!msg.is_read ? { fontWeight: 'bold' } : {}}>
                {msg.title}
              </span>
            </List.Item>
          ))}
        </List>
      )}
    </div>
  );
}
