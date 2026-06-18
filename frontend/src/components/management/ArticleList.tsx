import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, DatePicker } from 'antd';
import { SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { articleApi } from '../../services/api';

const { RangePicker } = DatePicker;

const ArticleList: React.FC = () => {
  const navigate = useNavigate();
  const [articles, setArticles] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 10,
    total: 0,
  });
  const [filters, setFilters] = useState({
    title: '',
    status: '',
    startDate: '',
    endDate: '',
  });

  // 获取文章列表
  const fetchArticles = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const params: any = {
        page,
        page_size: pageSize,
      };
      
      if (filters.title) params.title = filters.title;
      if (filters.status) params.status = filters.status;
      if (filters.startDate) params.start_date = filters.startDate;
      if (filters.endDate) params.end_date = filters.endDate;
      
      const response = await articleApi.list(params);
      setArticles(response.data.results || []);
      setPagination({
        current: page,
        pageSize,
        total: response.data.count || 0,
      });
    } catch (error) {
      console.error('获取文章列表失败:', error);
      message.error('获取文章列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 删除文章
  const handleDelete = async (id: number) => {
    try {
      await articleApi.delete(id);
      message.success('文章删除成功');
      fetchArticles(pagination.current, pagination.pageSize);
    } catch (error) {
      console.error('删除文章失败:', error);
      message.error('删除文章失败');
    }
  };

  // 搜索处理
  const handleSearch = () => {
    fetchArticles(1, pagination.pageSize);
  };

  // 重置搜索
  const handleReset = () => {
    setFilters({
      title: '',
      status: '',
      startDate: '',
      endDate: '',
    });
    fetchArticles(1, pagination.pageSize);
  };

  // 分页变化
  const handleTableChange = (pagination: any) => {
    fetchArticles(pagination.current, pagination.pageSize);
  };

  // 状态标签
  const getStatusTag = (status: string) => {
    switch (status) {
      case 'draft':
        return <Tag color="blue">草稿</Tag>;
      case 'published':
        return <Tag color="green">已发布</Tag>;
      case 'archived':
        return <Tag color="gray">已归档</Tag>;
      default:
        return <Tag>{status}</Tag>;
    }
  };

  // 列表列配置
  const columns = [
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      render: (text: string, record: any) => (
        <a onClick={() => navigate(`/articles/${record.id}`)}>{text}</a>
      ),
    },
    {
      title: '分类',
      dataIndex: 'categories',
      key: 'categories',
      render: (categories: any[]) => 
        categories.map((cat: any) => cat.name).join(', ') || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: getStatusTag,
    },
    {
      title: '发布时间',
      dataIndex: 'published_at',
      key: 'published_at',
      render: (date: string) => date ? new Date(date).toLocaleDateString() : '-',
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (date: string) => date ? new Date(date).toLocaleDateString() : '-',
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space size="middle">
          <Button 
            icon={<EditOutlined />} 
            size="small"
            onClick={() => navigate(`/articles/${record.id}/edit`)}
          >
            编辑
          </Button>
          <Popconfirm
            title="确定要删除此文章吗？"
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
    fetchArticles();
  }, []);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>文章管理</h2>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => navigate('/articles/create')}
        >
          新建文章
        </Button>
      </div>

      {/* 搜索区域 */}
      <div style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>标题:</span>
            <input
              type="text"
              value={filters.title}
              onChange={(e) => setFilters({...filters, title: e.target.value})}
              placeholder="请输入标题"
              style={{ width: 200, padding: '4px 8px', border: '1px solid #d9d9d9', borderRadius: 4 }}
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
              <option value="draft">草稿</option>
              <option value="published">已发布</option>
              <option value="archived">已归档</option>
            </select>
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>时间范围:</span>
            <RangePicker
              onChange={(dates) => {
                if (dates && dates[0] && dates[1]) {
                  setFilters({
                    ...filters,
                    startDate: dates[0].toISOString().split('T')[0],
                    endDate: dates[1].toISOString().split('T')[0],
                  });
                }
              }}
            />
          </div>
          <div>
            <Button onClick={handleSearch} icon={<SearchOutlined />}>搜索</Button>
            <Button onClick={handleReset} style={{ marginLeft: 8 }}>重置</Button>
          </div>
        </div>
      </div>

      {/* 文章列表 */}
      <Table
        columns={columns}
        dataSource={articles}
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

export default ArticleList;