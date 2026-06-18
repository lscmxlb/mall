import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Upload, Image, Tag } from 'antd';
import { SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined, UploadOutlined, StarOutlined } from '@ant-design/icons';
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
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 10,
    total: 0,
  });

  // 获取产品图片列表
  const fetchImages = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const response = await productApi.getProductImages(Number(params.id));
      setImages(response.data || []);
      setPagination({
        current: page,
        pageSize,
        total: response.data?.length || 0,
      });
    } catch (error) {
      console.error('获取产品图片列表失败:', error);
      message.error('获取产品图片列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 设置主图
  const handleSetPrimary = async (id: number) => {
    try {
      await productApi.setProductImagePrimary(id);
      message.success('主图设置成功');
      fetchImages();
    } catch (error) {
      console.error('设置主图失败:', error);
      message.error('设置主图失败');
    }
  };

  // 删除图片
  const handleDelete = async (id: number) => {
    try {
      await productApi.deleteProductImage(id);
      message.success('图片删除成功');
      fetchImages();
    } catch (error) {
      console.error('删除图片失败:', error);
      message.error('删除图片失败');
    }
  };

  // 上传图片处理
  const handleUpload = (info: any) => {
    if (info.file.status === 'done') {
      message.success('图片上传成功');
      fetchImages();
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
      render: (image: any) => (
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
          {image && images.find(img => img.id === image.id)?.is_primary && (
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
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: ProductImage) => (
        <Space size="middle">
          {!record.is_primary && (
            <Button 
              icon={<StarOutlined />} 
              size="small"
              onClick={() => handleSetPrimary(record.id)}
              type="text"
              style={{ color: '#f5222d' }}
            >
              设为主图
            </Button>
          )}
          <Popconfirm
            title="确定要删除此图片吗？"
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

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>产品图片管理</h2>
        <Space>
          <Button 
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate(`/products/${params.id}`)}
          >
            返回产品详情
          </Button>
          <Upload
            name="file"
            action={`/api/products/${params.id}/images/create/`}
            headers={{ Authorization: `Bearer ${localStorage.getItem('token')}` }}
            onChange={handleUpload}
            showUploadList={false}
          >
            <Button icon={<UploadOutlined />}>上传图片</Button>
          </Upload>
        </Space>
      </div>

      {/* 产品图片列表 */}
      <Table
        columns={columns}
        dataSource={images}
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showTotal: (total: number) => `共 ${total} 张`,
        }}
        rowKey="id"
      />
    </div>
  );
};

export default ProductImageList;