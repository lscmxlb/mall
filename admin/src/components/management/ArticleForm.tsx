import React, { useState, useEffect } from 'react';
import { Form, Input, Button, DatePicker, Space, message, Upload, Image, Select } from 'antd';
import { PlusOutlined, UploadOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { articleApi } from '../../services/api';
import RelationSelector from '../../RelationSelector';

const { TextArea } = Input;
const { RangePicker } = DatePicker;

interface ArticleFormData {
  title: string;
  slug: string;
  excerpt: string;
  content: string;
  status: 'draft' | 'published' | 'archived';
  published_at?: string;
  categories: number[];
  tags: number[];
  featured_image?: number;
  read_time: number;
  views: number;
}

const ArticleForm: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<any[]>([]);
  const [tags, setTags] = useState<any[]>([]);
  const [featuredImage, setFeaturedImage] = useState<string | null>(null);
  const [isEditing, setIsEditing] = useState(false);

  // 获取分类和标签数据
  const fetchCategoriesAndTags = async () => {
    try {
      // 这里需要从content app获取分类和标签，假设API结构
      // 由于没有具体的content API，这里使用模拟数据
      setCategories([
        { id: 1, name: '新闻' },
        { id: 2, name: '技术' },
        { id: 3, name: '产品' },
        { id: 4, name: '市场' },
      ]);
      setTags([
        { id: 1, name: '前端' },
        { id: 2, name: '后端' },
        { id: 3, name: '数据库' },
        { id: 4, name: '云计算' },
      ]);
    } catch (error) {
      console.error('获取分类和标签失败:', error);
    }
  };

  // 加载文章详情（编辑模式）
  const loadArticle = async (id: number) => {
    try {
      const response = await articleApi.detail(id);
      const article = response.data;
      
      form.setFieldsValue({
        title: article.title,
        slug: article.slug,
        excerpt: article.excerpt,
        content: article.content,
        status: article.status,
        published_at: article.published_at ? new Date(article.published_at) : undefined,
        categories: article.categories.map((cat: any) => cat.id),
        tags: article.tags.map((tag: any) => tag.id),
        featured_image: article.featured_image?.id,
        read_time: article.read_time,
        views: article.views,
      });
      
      if (article.featured_image?.url) {
        setFeaturedImage(article.featured_image.url);
      }
    } catch (error) {
      console.error('加载文章详情失败:', error);
      message.error('加载文章详情失败');
    }
  };

  // 提交表单
  const onFinish = async (values: ArticleFormData) => {
    setLoading(true);
    try {
      const formData = {
        ...values,
        published_at: values.published_at ? values.published_at.toISOString().split('T')[0] : undefined,
      };

      if (params.id) {
        // 编辑模式
        await articleApi.update(Number(params.id), formData);
        message.success('文章更新成功');
      } else {
        // 创建模式
        await articleApi.create(formData);
        message.success('文章创建成功');
      }
      
      navigate('/articles');
    } catch (error) {
      console.error('提交文章失败:', error);
      message.error('提交文章失败');
    } finally {
      setLoading(false);
    }
  };

  // 上传图片处理
  const handleUpload = (info: any) => {
    if (info.file.status === 'done') {
      // 假设上传成功返回图片URL
      const imageUrl = info.file.response?.url || URL.createObjectURL(info.file.originFileObj);
      setFeaturedImage(imageUrl);
      form.setFieldsValue({ featured_image: info.file.response?.id || 1 });
    }
  };

  useEffect(() => {
    fetchCategoriesAndTags();
    
    if (params.id) {
      setIsEditing(true);
      loadArticle(Number(params.id));
    }
  }, [params.id]);

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2>{isEditing ? '编辑文章' : '新建文章'}</h2>
      </div>

      <Form
        form={form}
        layout="vertical"
        onFinish={onFinish}
        initialValues={{
          status: 'draft',
          read_time: 0,
          views: 0,
        }}
      >
        {/* 基本信息 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="title"
            label="标题"
            rules={[{ required: true, message: '请输入文章标题' }]}
          >
            <Input placeholder="请输入文章标题" />
          </Form.Item>
          
          <Form.Item
            name="slug"
            label="Slug"
            rules={[{ required: true, message: '请输入Slug' }]}
          >
            <Input placeholder="请输入Slug（用于URL）" />
          </Form.Item>
        </div>

        {/* 状态和发布时间 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="status"
            label="状态"
            rules={[{ required: true, message: '请选择文章状态' }]}
          >
            <Select placeholder="请选择状态">
              <Option value="draft">草稿</Option>
              <Option value="published">已发布</Option>
              <Option value="archived">已归档</Option>
            </Select>
          </Form.Item>
          
          <Form.Item
            name="published_at"
            label="发布时间"
          >
            <DatePicker 
              showTime 
              placeholder="选择发布时间"
              style={{ width: '100%' }}
            />
          </Form.Item>
        </div>

        {/* 分类和标签 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="categories"
            label="分类"
          >
            <Select mode="multiple" placeholder="请选择分类">
              {categories.map(category => (
                <Option key={category.id} value={category.id}>{category.name}</Option>
              ))}
            </Select>
          </Form.Item>
          
          <Form.Item
            name="tags"
            label="标签"
          >
            <Select mode="multiple" placeholder="请选择标签">
              {tags.map(tag => (
                <Option key={tag.id} value={tag.id}>{tag.name}</Option>
              ))}
            </Select>
          </Form.Item>
        </div>

        {/* 摘要和内容 */}
        <Form.Item
          name="excerpt"
          label="摘要"
        >
          <TextArea rows={3} placeholder="请输入文章摘要" />
        </Form.Item>

        <Form.Item
          name="content"
          label="内容"
          rules={[{ required: true, message: '请输入文章内容' }]}
        >
          <TextArea rows={10} placeholder="请输入文章内容" />
        </Form.Item>

        {/* 特色图片 */}
        <Form.Item
          name="featured_image"
          label="特色图片"
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            {featuredImage && (
              <div style={{ position: 'relative' }}>
                <Image 
                  src={featuredImage} 
                  alt="特色图片" 
                  width={200} 
                  height={150} 
                  style={{ objectFit: 'cover', borderRadius: 4 }}
                />
                <Button 
                  type="text" 
                  size="small"
                  onClick={() => setFeaturedImage(null)}
                  style={{ position: 'absolute', top: 4, right: 4 }}
                >
                  ×
                </Button>
              </div>
            )}
            <Upload
              name="file"
              action="/api/upload/" // 需要替换为实际的上传接口
              headers={{ Authorization: `Bearer ${localStorage.getItem('token')}` }}
              onChange={handleUpload}
              showUploadList={false}
            >
              <Button icon={<UploadOutlined />}>上传图片</Button>
            </Upload>
          </div>
        </Form.Item>

        {/* 其他信息 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="read_time"
            label="阅读时间（分钟）"
            rules={[{ required: true, message: '请输入阅读时间' }]}
          >
            <Input type="number" placeholder="请输入阅读时间" />
          </Form.Item>
          
          <Form.Item
            name="views"
            label="浏览量"
            rules={[{ required: true, message: '请输入浏览量' }]}
          >
            <Input type="number" placeholder="请输入浏览量" />
          </Form.Item>
        </div>

        {/* 操作按钮 */}
        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={loading}>
              {isEditing ? '更新文章' : '创建文章'}
            </Button>
            <Button onClick={() => navigate('/articles')}>
              取消
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </div>
  );
};

export default ArticleForm;