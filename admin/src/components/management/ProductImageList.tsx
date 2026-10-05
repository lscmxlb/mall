import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Image, Tag, Upload, Popconfirm } from 'antd';
import { ArrowLeftOutlined, ReloadOutlined, StarOutlined, UploadOutlined } from '@ant-design/icons';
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

  // 上传素材并关联到当前产品（首图默认设为主图）
  const handleUpload = async (options: any) => {
    const { file, onSuccess, onError } = options;
    try {
      const formData = new FormData();
      formData.append('file', file as File);
      formData.append('title', (file as File).name);
      formData.append('file_type', 'image');
      const uploaded = await productApi.uploadMedia(formData);
      await productApi.createProductImage(Number(params.id), {
        media_id: uploaded.data.id,
        is_primary: images.length === 0,
      });
      message.success('图片已上传');
      onSuccess?.(uploaded.data);
      fetchImages();
    } catch (error: any) {
      message.error(error?.message || '上传失败');
      onError?.(error);
    }
  };

  const handleSetPrimary = async (record: ProductImage) => {
    try {
      await productApi.updateProductImage(Number(params.id), record.id, { is_primary: true });
      message.success('已设为主图');
      fetchImages();
    } catch (error: any) {
      message.error(error?.message || '设置失败');
    }
  };

  const handleDelete = async (record: ProductImage) => {
    try {
      await productApi.deleteProductImage(Number(params.id), record.id);
      message.success('已删除');
      fetchImages();
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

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
      title: '存储',
      dataIndex: 'image',
      key: 'storage',
      render: (image: any) => (
        <Tag color={image?.storage === 'oss' ? 'blue' : 'default'}>
          {image?.storage === 'oss' ? '对象存储' : '本地'}
        </Tag>
      ),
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
    {
      title: '操作',
      key: 'actions',
      render: (_: any, record: ProductImage) => (
        <Space>
          <Button
            type="link"
            size="small"
            disabled={record.is_primary}
            onClick={() => handleSetPrimary(record)}
          >
            设为主图
          </Button>
          <Popconfirm
            title="确定删除该图片关联？"
            description="素材本身会保留，可再次关联。"
            onConfirm={() => handleDelete(record)}
          >
            <Button type="link" size="small" danger>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>产品图片管理</h2>
        <Space>
          <Upload accept="image/*" showUploadList={false} customRequest={handleUpload}>
            <Button type="primary" icon={<UploadOutlined />}>
              上传图片
            </Button>
          </Upload>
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
