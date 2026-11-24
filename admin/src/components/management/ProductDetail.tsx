import React, { useState, useEffect } from 'react';
import { Card, Button, Tag, Divider, Space, Image, Tabs, Table, message } from 'antd';
import { EditOutlined, DeleteOutlined, ArrowLeftOutlined, PictureOutlined, AppstoreOutlined, FileTextOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi } from '../../services/api';
import ProductImageList from './ProductImageList';
import ProductPreview from './product/ProductPreview';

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
      message.error('获取产品详情失败');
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
      case 'published':
        return <Tag color="green">已发布</Tag>;
      case 'draft':
        return <Tag color="blue">草稿</Tag>;
      case 'archived':
        return <Tag color="red">已归档</Tag>;
      default:
        return <Tag>{product.status}</Tag>;
    }
  };

  const priceMin = Number(product.price_min || 0);
  const priceMax = Number(product.price_max || 0);

  // SKU 列表列配置
  const skuColumns = [
    { title: '规格', dataIndex: 'spec_display', key: 'spec_display', render: (v: string) => v || '默认规格' },
    { title: 'SKU编码', dataIndex: 'code', key: 'code', render: (v: string) => v || '-' },
    { title: '价格', dataIndex: 'price', key: 'price', render: (v: string) => `¥${v}` },
    {
      title: '原价',
      dataIndex: 'original_price',
      key: 'original_price',
      render: (v: string) => v ? <span style={{ textDecoration: 'line-through', color: '#999' }}>¥{v}</span> : '-',
    },
    { title: '成本', dataIndex: 'cost', key: 'cost', render: (v: string) => v ? `¥${v}` : '-' },
    {
      title: '库存',
      dataIndex: 'stock',
      key: 'stock',
      render: (v: number) => <Tag color={v > 0 ? 'success' : 'error'}>{v}件</Tag>,
    },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      render: (v: boolean) => <Tag color={v ? 'blue' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
  ];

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
                  <strong>物料类型:</strong> {product.material_type_display || product.material_type}
                </div>
                <div>
                  <strong>价格:</strong>
                  {priceMax > priceMin ? (
                    <span style={{ fontWeight: 'bold', marginLeft: 4 }}>¥{priceMin.toFixed(2)} ~ ¥{priceMax.toFixed(2)}</span>
                  ) : (
                    <span style={{ fontWeight: 'bold', marginLeft: 4 }}>¥{priceMin.toFixed(2)}</span>
                  )}
                </div>
                <div>
                  <strong>库存:</strong> 
                  <Tag color={product.stock > 0 ? 'success' : 'error'}>
                    {product.stock > 0 ? `${product.stock}件` : '缺货'}
                  </Tag>
                </div>
                <div>
                  <strong>多规格:</strong> {product.has_specs ? '是' : '否'}
                </div>
                <div>
                  <strong>推荐:</strong> {product.is_featured ? '是' : '否'}
                </div>
                <div>
                  <strong>商城状态:</strong> {product.listing_status === 'on_sale' ? '在售' : product.listing_status === 'off_sale' ? '下架' : '未知'}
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
                <div>
                  <strong>起购/限购:</strong> {product.min_order_quantity} / {product.max_purchase_quantity || '不限'}
                </div>
              </div>

              <Divider />

              <div>
                <strong>摘要:</strong>
                <p style={{ marginTop: 8 }}>{product.summary || '无摘要'}</p>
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

          <TabPane tab={<span><FileTextOutlined /> 商品详情</span>} key="detail">
            <div style={{ display: 'flex', gap: 24, alignItems: 'flex-start', flexWrap: 'wrap' }}>
              <ProductPreview
                title={product.title}
                price={priceMax > priceMin ? `${priceMin.toFixed(2)} 起` : priceMin.toFixed(2)}
                summary={product.summary}
                content={product.content}
                params={product.params || []}
                serviceTags={product.service_tags || []}
                imageUrl={product.featured_image?.absolute_url || product.featured_image?.url}
              />
              <div style={{ flex: 1, minWidth: 280 }}>
                <div style={{ marginBottom: 12 }}>
                  <strong>服务保障:</strong>{' '}
                  {(product.service_tags || []).length
                    ? product.service_tags.map((t: string) => <Tag key={t} color="orange">{t}</Tag>)
                    : '-'}
                </div>
                <div style={{ marginBottom: 12 }}>
                  <strong>自定义参数:</strong>{' '}
                  {(product.params || []).length ? `${product.params.length} 条` : '-'}
                </div>
                {product.video_url && (
                  <div>
                    <strong>商品视频:</strong>{' '}
                    <a href={product.video_url} target="_blank" rel="noopener noreferrer">{product.video_url}</a>
                  </div>
                )}
              </div>
            </div>
          </TabPane>

          <TabPane tab={<span><AppstoreOutlined /> SKU（{product.skus?.length || 0}）</span>} key="skus">
            <Table
              columns={skuColumns}
              dataSource={product.skus || []}
              rowKey="id"
              pagination={false}
              size="small"
            />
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
