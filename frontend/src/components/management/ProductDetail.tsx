import React, { useState, useEffect } from 'react';
import { Card, Button, Tag, Divider, Space, Image, Tabs } from 'antd';
import { EditOutlined, DeleteOutlined, ArrowLeftOutlined, PictureOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi } from '../../services/api';
import ProductImageList from './ProductImageList';

const { TabPane } = Tabs;

const ProductDetail: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [product, setProduct] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('content');

  // 获取产品详情
  const fetchProduct = async (id: number) => {
    setLoading(true);
    try {
      const response = await productApi.detail(id);
      setProduct(response.data);
    } catch (error) {
      console.error('获取产品详情失败:', error);
    } finally {
      setLoading(false);
    }
  };

  // 删除产品
  const handleDelete = async () => {
    try {
      await productApi.delete(Number(params.id));
      message.success('产品删除成功');
      navigate('/products');
    } catch (error) {
      console.error('删除产品失败:', error);
      message.error('删除产品失败');
    }
  };

  useEffect(() => {
    if (params.id) {
      fetchProduct(Number(params.id));
    }
  }, [params.id]);

  if (loading) {
    return <div>加载中...</div>;
  }

  if (!product) {
    return <div>产品不存在</div>;
  }

  // 状态标签
  const getStatusTag = () => {
    switch (product.status) {
      case 'active':
        return <Tag color="green">上架</Tag>;
      case 'inactive':
        return <Tag color="red">下架</Tag>;
      case 'draft':
        return <Tag color="blue">草稿</Tag>;
      default:
        return <Tag>{product.status}</Tag>;
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Button 
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate('/products')}
          style={{ marginBottom: 12 }}
        >
          返回列表
        </Button>
        <Space>
          <Button 
            icon={<EditOutlined />}
            onClick={() => navigate(`/products/${product.id}/edit`)}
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

      <Card title={product.title} extra={getStatusTag()}>
        <Tabs activeKey={activeTab} onChange={(key) => setActiveTab(key)}>
          <TabPane tab={<span><PictureOutlined /> 产品信息</span>} key="content">
            <div style={{ marginBottom: 16 }}>
              {product.featured_image && (
                <div style={{ marginBottom: 16 }}>
                  <Image 
                    src={product.featured_image.url} 
                    alt={product.title} 
                    style={{ width: '100%', maxHeight: 300, objectFit: 'cover', borderRadius: 4 }}
                  />
                </div>
              )}
              
              <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 16 }}>
                <div>
                  <strong>SKU:</strong> {product.sku}
                </div>
                <div>
                  <strong>价格:</strong> 
                  <span style={{ fontWeight: 'bold', marginLeft: 4 }}>¥{product.price}</span>
                  {product.original_price && (
                    <span style={{ marginLeft: 4, textDecoration: 'line-through', color: '#999' }}>
                      ¥{product.original_price}
                    </span>
                  )}
                </div>
                <div>
                  <strong>库存:</strong> 
                  <Tag color={product.stock > 0 ? 'success' : 'error'}>
                    {product.stock > 0 ? `${product.stock}件` : '缺货'}
                  </Tag>
                </div>
                <div>
                  <strong>推荐:</strong> {product.is_featured ? '是' : '否'}
                </div>
              </div>

              <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', marginBottom: 16 }}>
                <div>
                  <strong>分类:</strong> {product.categories.map((cat: any) => cat.name).join(', ') || '-'}
                </div>
                <div>
                  <strong>标签:</strong> {product.tags.map((tag: any) => tag.name).join(', ') || '-'}
                </div>
                {product.weight && (
                  <div>
                    <strong>重量:</strong> {product.weight}kg
                  </div>
                )}
                {product.dimensions && (
                  <div>
                    <strong>尺寸:</strong> {product.dimensions}
                  </div>
                )}
              </div>

              <Divider />

              <div>
                <strong>摘要:</strong>
                <p style={{ marginTop: 8 }}>{product.excerpt || '无摘要'}</p>
              </div>

              <Divider />

              <div>
                <strong>详细描述:</strong>
                <div 
                  dangerouslySetInnerHTML={{ __html: product.content }} 
                  style={{ marginTop: 8, lineHeight: 1.6 }}
                />
              </div>

              <Divider />

              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 16 }}>
                <div>
                  <strong>创建时间:</strong> {new Date(product.created_at).toLocaleString()}
                </div>
                <div>
                  <strong>更新时间:</strong> {new Date(product.updated_at).toLocaleString()}
                </div>
              </div>
            </div>
          </TabPane>
          
          <TabPane tab={<span><PictureOutlined /> 图片管理</span>} key="images">
            <ProductImageList />
          </TabPane>
        </Tabs>
      </Card>
    </div>
  );
};

export default ProductDetail;