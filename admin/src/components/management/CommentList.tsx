import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, Input } from 'antd';
import { SearchOutlined, DeleteOutlined, CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { articleApi } from '../../services/api';

interface Comment {
  id: number;
  article: number;
  author: number;
  author_name?: string;
  author_email?: string;
  content: string;
  parent?: number;
  created_at: string;
  updated_at: string;
  status: 'pending' | 'approved' | 'rejected';
}

const CommentList: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [comments, setComments] = useState<Comment[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 10,
    total: 0,
  });
  const [filters, setFilters] = useState({
    author: '',
    status: '',
    startDate: '',
    endDate: '',
  });

  // 获取评论列表
  const fetchComments = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const query: any = {
        page,
        page_size: pageSize,
      };

      if (filters.author) query.author = filters.author;
      if (filters.status) query.status = filters.status;
      if (filters.startDate) query.start_date = filters.startDate;
      if (filters.endDate) query.end_date = filters.endDate;

      const response = await articleApi.getArticleComments(Number(params.id), query);
      // 后端列表接口未分页，兼容纯数组与 DRF 分页两种响应
      const payload = response.data;
      const list: Comment[] = Array.isArray(payload) ? payload : (payload?.results || []);
      setComments(list);
      setPagination({
        current: page,
        pageSize,
        total: Array.isArray(payload) ? list.length : (payload?.count || 0),
      });
    } catch (error) {
      console.error('获取评论列表失败:', error);
      message.error('获取评论列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 审核评论（批准）
  const handleApprove = async (id: number) => {
    try {
      await articleApi.updateCommentStatus(id, 'approved');
      message.success('评论已批准');
      fetchComments(pagination.current, pagination.pageSize);
    } catch (error) {
      console.error('批准评论失败:', error);
      message.error('批准评论失败');
    }
  };

  // 审核评论（拒绝）
  const handleReject = async (id: number) => {
    try {
      await articleApi.updateCommentStatus(id, 'rejected');
      message.success('评论已拒绝');
      fetchComments(pagination.current, pagination.pageSize);
    } catch (error) {
      console.error('拒绝评论失败:', error);
      message.error('拒绝评论失败');
    }
  };

  // 删除评论
  const handleDelete = async (id: number) => {
    try {
      await articleApi.deleteComment(id);
      message.success('评论删除成功');
      fetchComments(pagination.current, pagination.pageSize);
    } catch (error) {
      console.error('删除评论失败:', error);
      message.error('删除评论失败');
    }
  };

  // 搜索处理
  const handleSearch = () => {
    fetchComments(1, pagination.pageSize);
  };

  // 重置搜索
  const handleReset = () => {
    setFilters({
      author: '',
      status: '',
      startDate: '',
      endDate: '',
    });
    fetchComments(1, pagination.pageSize);
  };

  // 分页变化
  const handleTableChange = (pagination: any) => {
    fetchComments(pagination.current, pagination.pageSize);
  };

  // 状态标签
  const getStatusTag = (status: string) => {
    switch (status) {
      case 'pending':
        return <Tag color="blue">待审核</Tag>;
      case 'approved':
        return <Tag color="green">已批准</Tag>;
      case 'rejected':
        return <Tag color="red">已拒绝</Tag>;
      default:
        return <Tag>{status}</Tag>;
    }
  };

  // 列表列配置
  const columns = [
    {
      title: '作者',
      dataIndex: 'author',
      key: 'author',
      render: (author: number, record: Comment) => (
        <div>
          <div>{record.author_name || `用户 #${author}`}</div>
          <div style={{ color: '#999', fontSize: '12px' }}>{record.author_email || ''}</div>
        </div>
      ),
    },
    {
      title: '内容',
      dataIndex: 'content',
      key: 'content',
      render: (content: string) => (
        <div style={{ maxWidth: 300, wordBreak: 'break-word' }}>
          {content.length > 100 ? `${content.substring(0, 100)}...` : content}
        </div>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: getStatusTag,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => date ? new Date(date).toLocaleString() : '-',
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: Comment) => (
        <Space size="middle">
          {record.status === 'pending' && (
            <>
              <Button 
                icon={<CheckCircleOutlined />} 
                size="small"
                onClick={() => handleApprove(record.id)}
                type="text"
                style={{ color: '#52c41a' }}
              >
                批准
              </Button>
              <Button 
                icon={<CloseCircleOutlined />} 
                size="small"
                onClick={() => handleReject(record.id)}
                type="text"
                style={{ color: '#f5222d' }}
              >
                拒绝
              </Button>
            </>
          )}
          <Popconfirm
            title="确定要删除此评论吗？"
            onConfirm={() => handleDelete(record.id)}
            okText="是"
            cancelText="否"
          >
            <Button icon={<DeleteOutlined />} size="small" danger>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  useEffect(() => {
    if (params.id) {
      fetchComments();
    }
  }, [params.id]);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>文章评论管理</h2>
        <Button 
          onClick={() => navigate(`/articles/${params.id}`)}
        >
          返回文章详情
        </Button>
      </div>

      {/* 搜索区域 */}
      <div style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>作者:</span>
            <Input
              value={filters.author}
              onChange={(e) => setFilters({...filters, author: e.target.value})}
              placeholder="请输入作者用户名或邮箱"
              style={{ width: 200 }}
            />
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>状态:</span>
            <select
              value={filters.status}
              onChange={(e) => setFilters({...filters, status: e.target.value})}
              style={{ width: 120, padding: '4px 8px', border: '1px solid #d9d9d9', borderRadius: 4 }}
            >
              <option value="">全部</option>
              <option value="pending">待审核</option>
              <option value="approved">已批准</option>
              <option value="rejected">已拒绝</option>
            </select>
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>时间范围:</span>
            <Space.Compact>
              <Input
                value={filters.startDate}
                onChange={(e) => setFilters({...filters, startDate: e.target.value})}
                placeholder="开始日期"
                style={{ width: 120 }}
                type="date"
              />
              <Input
                value={filters.endDate}
                onChange={(e) => setFilters({...filters, endDate: e.target.value})}
                placeholder="结束日期"
                style={{ width: 120 }}
                type="date"
              />
            </Space.Compact>
          </div>
          <div>
            <Button onClick={handleSearch} icon={<SearchOutlined />}>搜索</Button>
            <Button onClick={handleReset} style={{ marginLeft: 8 }}>重置</Button>
          </div>
        </div>
      </div>

      {/* 评论列表 */}
      <Table
        columns={columns}
        dataSource={comments}
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showTotal: (total: number) => `共 ${total} 条`,
        }}
        onChange={handleTableChange}
        rowKey="id"
      />
    </div>
  );
};

export default CommentList;