import React, { useState, useEffect } from 'react';
import { Descriptions, Card, Button, Space, Tag, Spin, message, Input, Divider } from 'antd';
import { ArrowLeftOutlined, SendOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { reviewApi } from '../../services/reviewApi';

const { TextArea } = Input;
const statusLabels: Record<string, string> = { published: '已发布', hidden: '已隐藏', pending_review: '待审核' };
const statusColors: Record<string, string> = { published: 'green', hidden: 'default', pending_review: 'orange' };

const ReviewDetail: React.FC = () => {
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const [review, setReview] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [replyText, setReplyText] = useState('');
  const [replyLoading, setReplyLoading] = useState(false);

  useEffect(() => {
    if (id) fetchReview(Number(id));
  }, [id]);

  const fetchReview = async (reviewId: number) => {
    setLoading(true);
    try {
      const res = await reviewApi.detail(reviewId);
      const data = res?.data ?? res;
      setReview(data);
      setReplyText(data.merchant_reply || '');
    } catch {
      message.error('获取评价详情失败');
    } finally {
      setLoading(false);
    }
  };

  const handleReply = async () => {
    if (!review || !replyText.trim()) return;
    setReplyLoading(true);
    try {
      await reviewApi.reply(review.id, { merchant_reply: replyText });
      message.success('回复成功');
      fetchReview(review.id);
    } catch {
      message.error('回复失败');
    } finally {
      setReplyLoading(false);
    }
  };

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;
  if (!review) return <div style={{ padding: 24 }}>评价不存在</div>;

  const renderStars = (rating: number) => <span style={{ color: '#faad14', fontSize: 16 }}>{'★'.repeat(rating)}{'☆'.repeat(5 - rating)}</span>;

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/reviews')}>返回列表</Button>
      </div>
      <Card title={`评价 #${review.id}`} extra={<Tag color={statusColors[review.status]}>{statusLabels[review.status]}</Tag>}>
        <Descriptions bordered column={2}>
          <Descriptions.Item label="用户">{review.user_name}</Descriptions.Item>
          <Descriptions.Item label="商户">{review.merchant_name}</Descriptions.Item>
          <Descriptions.Item label="商品">{review.product_name || '-'}</Descriptions.Item>
          <Descriptions.Item label="订单号">{review.order_number || '-'}</Descriptions.Item>
          <Descriptions.Item label="评分">{renderStars(review.rating)}</Descriptions.Item>
          <Descriptions.Item label="点赞数">{review.like_count}</Descriptions.Item>
          <Descriptions.Item label="创建时间">{review.created_at}</Descriptions.Item>
          <Descriptions.Item label="更新时间">{review.updated_at}</Descriptions.Item>
        </Descriptions>
        <Divider />
        <h4>评价内容</h4>
        <p>{review.content}</p>
        {review.image_urls && review.image_urls.length > 0 && (
          <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
            {review.image_urls.map((url: string, i: number) => (
              <img key={i} src={url} alt="" style={{ width: 100, height: 100, objectFit: 'cover', borderRadius: 4 }} />
            ))}
          </div>
        )}
        <Divider />
        <h4>商户回复</h4>
        <div style={{ background: '#f5f5f5', padding: 12, borderRadius: 4 }}>
          {review.merchant_reply ? (
            <>
              <p>{review.merchant_reply}</p>
              <small style={{ color: '#999' }}>回复于 {review.merchant_reply_at}</small>
            </>
          ) : (
            <p style={{ color: '#999' }}>暂无回复</p>
          )}
        </div>
        <div style={{ marginTop: 16 }}>
          <TextArea rows={3} value={replyText} onChange={e => setReplyText(e.target.value)} placeholder="输入回复内容" />
          <Button type="primary" icon={<SendOutlined />} style={{ marginTop: 8 }} loading={replyLoading} onClick={handleReply}>
            {review.merchant_reply ? '更新回复' : '回复评价'}
          </Button>
        </div>
      </Card>
    </div>
  );
};

export default ReviewDetail;
