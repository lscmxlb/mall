import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Image, Tag, Alert } from 'antd';
import { ArrowLeftOutlined, ReloadOutlined, StarOutlined } from '@ant-design/icons';
import { useNavigate, useParams } from 'react-router-dom';
import { productApi } from '../../services/api';

interface ProductImage {
  id: number;
  product: number;
  image: {
    id: number;
    url: string;
    title: string;
  };
  is_primary: boolean;
  sort_order: number;
}

const ProductImageList: React.FC = () => {
  const navigate = useNavigate();
  const params = useParams();
  const [images, setImages] = useState<ProductImage[]>([]);
  const [loading, setLoading] = useState(true);

  // 获取产品图片列表
  const fetchImages = async () => {
    setLoading(true);
    try {
      const response = await productApi.getProductImages(Number(params.id));
      setImages(response.data || []);
    } catch (error) {
      console.error('获取产品图片列表失败:', error);
      message.error('获取产品图片列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (params.id) {
      fetchImages();
    }
  }, [params.id]);

  // 列表列配置
  const columns = [
    {
      title: '图片',
      dataIndex: 'image',
      key: 'image',
      render: (image: any, record: ProductImage) => (
        <div style={{ width: 80, height: 60, position: 'relative' }}>
          {image && (
            <Image
              src={image.url}
              alt={image.title}
              width={80}
              height={60}
              style={{ objectFit: 'cover', borderRadius: 4 }}
            />
          )}
          {record.is_primary && (
            <StarOutlined
              style={{
                position: 'absolute',
                top: 4,
                right: 4,
                color: '#f5222d',
                fontSize: 16,
                backgroundColor: 'white',
                borderRadius: '50%',
                padding: 2,
              }}
            />
          )}
        </div>
      ),
    },
    {
      title: '标题',
      dataIndex: 'image',
      key: 'title',
      render: (image: any) => image?.title || '-',
    },
    {
      title: '排序',
      dataIndex: 'sort_order',
      key: 'sort_order',
    },
    {
      title: '状态',
      dataIndex: 'is_primary',
      key: 'is_primary',
      render: (isPrimary: boolean) => (
        <Tag color={isPrimary ? 'purple' : 'default'}>
          {isPrimary ? '主图' : '普通'}
        </Tag>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>产品图片管理</h2>
        <Space>
          <Button
            icon={<ReloadOutlined />}
            onClick={fetchImages}
          >
            刷新
          </Button>
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate(`/products/${params.id}`)}
          >
            返回产品详情
          </Button>
        </Space>
      </div>

      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="图片关联/上传/主图设置待素材（MediaFile）模块接入后开放，当前为只读视图。"
      />

      {/* 产品图片列表 */}
      <Table
        columns={columns}
        dataSource={images}
        loading={loading}
        pagination={false}
        rowKey="id"
      />
    </div>
  );
};

export default ProductImageList;
