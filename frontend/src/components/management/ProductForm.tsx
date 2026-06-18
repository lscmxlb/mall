import React, { useState, useEffect } from 'react';
import { Form, Input, Button, Select, DatePicker, Space, message, Upload, Image, Checkbox } from 'antd';
import { PlusOutlined, UploadOutlined, DollarOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi } from '../../services/api';

const { Option } = Select;
const { TextArea } = Input;

interface ProductFormData {
  title: string;
  slug: string;
  excerpt: string;
  content: string;
  status: 'active' | 'inactive' | 'draft';
  categories: number[];
  tags: number[];
  price: string;
  original_price?: string;
  stock: number;
  sku: string;
  weight?: string;
  dimensions?: string;
  is_featured: boolean;
  featured_image?: number;
}

const ProductForm: React.FC = () => {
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
      // 模拟数据，实际需要从content app获取
      setCategories([
        { id: 1, name: '电子产品' },
        { id: 2, name: '服装鞋帽' },
        { id: 3, name: '家居用品' },
        { id: 4, name: '图书音像' },
      ]);
      setTags([
        { id: 1, name: '新品' },
        { id: 2, name: '热销' },
        { id: 3, name: '促销' },
        { id: 4, name: '限量' },
      ]);
    } catch (error) {
      console.error('获取分类和标签失败:', error);
    }
  };

  // 加载产品详情（编辑模式）
  const loadProduct = async (id: number) => {
    try {
      const response = await productApi.detail(id);
      const product = response.data;
      
      form.setFieldsValue({
        title: product.title,
        slug: product.slug,
        excerpt: product.excerpt,
        content: product.content,
        status: product.status,
        categories: product.categories.map((cat: any) => cat.id),
        tags: product.tags.map((tag: any) => tag.id),
        price: product.price.toString(),
        original_price: product.original_price?.toString(),
        stock: product.stock,
        sku: product.sku,
        weight: product.weight?.toString(),
        dimensions: product.dimensions,
        is_featured: product.is_featured,
        featured_image: product.featured_image?.id,
      });
      
      if (product.featured_image?.url) {
        setFeaturedImage(product.featured_image.url);
      }
    } catch (error) {
      console.error('加载产品详情失败:', error);
      message.error('加载产品详情失败');
    }
  };

  // 提交表单
  const onFinish = async (values: ProductFormData) => {
    setLoading(true);
    try {
      const formData = {
        ...values,
        price: parseFloat(values.price),
        original_price: values.original_price ? parseFloat(values.original_price) : undefined,
        weight: values.weight ? parseFloat(values.weight) : undefined,
        stock: parseInt(values.stock.toString()),
      };

      if (params.id) {
        // 编辑模式
        await productApi.update(Number(params.id), formData);
        message.success('产品更新成功');
      } else {
        // 创建模式
        await productApi.create(formData);
        message.success('产品创建成功');
      }
      
      navigate('/products');
    } catch (error) {
      console.error('提交产品失败:', error);
      message.error('提交产品失败');
    } finally {
      setLoading(false);
    }
  };

  // 上传图片处理
  const handleUpload = (info: any) => {
    if (info.file.status === 'done') {
      const imageUrl = info.file.response?.url || URL.createObjectURL(info.file.originFileObj);
      setFeaturedImage(imageUrl);
      form.setFieldsValue({ featured_image: info.file.response?.id || 1 });
    }
  };

  useEffect(() => {
    fetchCategoriesAndTags();
    
    if (params.id) {
      setIsEditing(true);
      loadProduct(Number(params.id));
    }
  }, [params.id]);

  return (
    <div>
      <div style={{ marginBottom: 16 }}>
        <h2>{isEditing ? '编辑产品' : '新建产品'}</h2>
      </div>

      <Form
        form={form}
        layout="vertical"
        onFinish={onFinish}
        initialValues={{
          status: 'draft',
          stock: 0,
          is_featured: false,
        }}
      >
        {/* 基本信息 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="title"
            label="标题"
            rules={[{ required: true, message: '请输入产品标题' }]}
          >
            <Input placeholder="请输入产品标题" />
          </Form.Item>
          
          <Form.Item
            name="slug"
            label="Slug"
            rules={[{ required: true, message: '请输入Slug' }]}
          >
            <Input placeholder="请输入Slug（用于URL）" />
          </Form.Item>
        </div>

        {/* 状态和价格 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="status"
            label="状态"
            rules={[{ required: true, message: '请选择产品状态' }]}
          >
            <Select placeholder="请选择状态">
              <Option value="active">上架</Option>
              <Option value="inactive">下架</Option>
              <Option value="draft">草稿</Option>
            </Select>
          </Form.Item>
          
          <Form.Item
            name="price"
            label="价格"
            rules={[{ required: true, message: '请输入价格' }]}
          >
            <Input 
              prefix={<DollarOutlined />}
              type="number"
              step="0.01"
              placeholder="请输入价格"
            />
          </Form.Item>
        </div>

        {/* 原价和库存 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="original_price"
            label="原价"
          >
            <Input 
              prefix={<DollarOutlined />}
              type="number"
              step="0.01"
              placeholder="请输入原价（可选）"
            />
          </Form.Item>
          
          <Form.Item
            name="stock"
            label="库存"
            rules={[{ required: true, message: '请输入库存数量' }]}
          >
            <Input type="number" placeholder="请输入库存数量" />
          </Form.Item>
        </div>

        {/* SKU和推荐 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="sku"
            label="SKU"
            rules={[{ required: true, message: '请输入SKU' }]}
          >
            <Input placeholder="请输入SKU" />
          </Form.Item>
          
          <Form.Item
            name="is_featured"
            label="是否推荐"
            valuePropName="checked"
          >
            <Checkbox>推荐到首页</Checkbox>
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

        {/* 重量和尺寸 */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24, marginBottom: 24 }}>
          <Form.Item
            name="weight"
            label="重量（kg）"
          >
            <Input type="number" step="0.01" placeholder="请输入重量" />
          </Form.Item>
          
          <Form.Item
            name="dimensions"
            label="尺寸"
          >
            <Input placeholder="请输入尺寸（如：20x15x10cm）" />
          </Form.Item>
        </div>

        {/* 摘要和内容 */}
        <Form.Item
          name="excerpt"
          label="摘要"
        >
          <TextArea rows={3} placeholder="请输入产品摘要" />
        </Form.Item>

        <Form.Item
          name="content"
          label="详细描述"
        >
          <TextArea rows={6} placeholder="请输入产品详细描述" />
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

        {/* 操作按钮 */}
        <Form.Item>
          <Space>
            <Button type="primary" htmlType="submit" loading={loading}>
              {isEditing ? '更新产品' : '创建产品'}
            </Button>
            <Button onClick={() => navigate('/products')}>
              取消
            </Button>
          </Space>
        </Form.Item>
      </Form>
    </div>
  );
};

export default ProductForm;