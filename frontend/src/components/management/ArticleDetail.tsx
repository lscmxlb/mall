import React, { useState, useEffect } from 'react';
import { Card, Button, Tag, Divider, Space, message, Tabs } from 'antd';
import { EditOutlined, DeleteOutlined, ArrowLeftOutlined, CommentOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { articleApi } from '../../services/api';
import CommentList from './CommentList';

const { TabPane } = Tabs;

const ArticleDetail: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [article, setArticle] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('content');

  // 获取文章详情
  const fetchArticle = async (id: number) => {
    setLoading(true);
    try {
      const response = await articleApi.detail(id);
      setArticle(response.data);
    } catch (error) {
      console.error('获取文章详情失败:', error);
      message.error('获取文章详情失败');
    } finally {
      setLoading(false);
    }
  };

  // 删除文章
  const handleDelete = async () => {
    try {
      await articleApi.delete(Number(params.id));
      message.success('文章删除成功');
      navigate('/articles');
    } catch (error) {
      console.error('删除文章失败:', error);
      message.error('删除文章失败');
    }
  };

  useEffect(() => {
    if (params.id) {
      fetchArticle(Number(params.id));
    }
  }, [params.id]);

  if (loading) {
    return <div>加载中...</div>;
  }

  if (!article) {
    return <div>文章不存在</div>;
  }

  // 状态标签
  const getStatusTag = () => {
    switch (article.status) {
      case 'draft':
        return <Tag color="blue">草稿</Tag>;
      case 'published':
        return <Tag color="green">已发布</Tag>;
      case 'archived':
        return <Tag color="gray">已归档</Tag>;
      default:
        return <Tag>{article.status}</Tag>;
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Button 
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate('/articles')}
          style={{ marginBottom: 12 }}
        >
          返回列表
        </Button>
        <Space>
          <Button 
            icon={<EditOutlined />}
            onClick={() => navigate(`/articles/${article.id}/edit`)}
          >
            编辑
          </Button>
          <Button 
            icon={<DeleteOutlined />}
            danger
            onClick={handleDelete}
          >
            删除
          </Button>
        </Space>
      </div>

      <Card title={article.title} extra={getStatusTag()}>
        <Tabs activeKey={activeTab} onChange={(key) => setActiveTab(key)}>
          <TabPane tab={<span><CommentOutlined /> 内容</span>} key="content">
            <div style={{ marginBottom: 16 }}>
              {article.featured_image && (
                <div style={{ marginBottom: 16 }}>
                  <img 
                    src={article.featured_image.url} 
                    alt={article.title} 
                    style={{ width: '100%', maxHeight: 300, objectFit: 'cover', borderRadius: 4 }}
                  />
                </div>
              )}
              
              <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 16 }}>
                <div>
                  <strong>分类:</strong> {article.categories.map((cat: any) => cat.name).join(', ') || '-'}
                </div>
                <div>
                  <strong>标签:</strong> {article.tags.map((tag: any) => tag.name).join(', ') || '-'}
                </div>
                <div>
                  <strong>阅读时间:</strong> {article.read_time} 分钟
                </div>
                <div>
                  <strong>浏览量:</strong> {article.views}
                </div>
              </div>

              <Divider />

              <div>
                <strong>摘要:</strong>
                <p style={{ marginTop: 8 }}>{article.excerpt || '无摘要'}</p>
              </div>

              <Divider />

              <div>
                <strong>内容:</strong>
                <div 
                  dangerouslySetInnerHTML={{ __html: article.content }} 
                  style={{ marginTop: 8, lineHeight: 1.6 }}
                />
              </div>

              <Divider />

              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 16 }}>
                <div>
                  <strong>创建时间:</strong> {new Date(article.created_at).toLocaleString()}
                </div>
                <div>
                  <strong>更新时间:</strong> {new Date(article.updated_at).toLocaleString()}
                </div>
                {article.published_at && (
                  <div>
                    <strong>发布时间:</strong> {new Date(article.published_at).toLocaleString()}
                  </div>
                )}
              </div>
            </div>
          </TabPane>
          
          <TabPane tab={<span><CommentOutlined /> 评论管理</span>} key="comments">
            <CommentList />
          </TabPane>
        </Tabs>
      </Card>
    </div>
  );
};

export default ArticleDetail;