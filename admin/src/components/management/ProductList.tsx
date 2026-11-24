import React, { useState, useEffect } from 'react';
import { Table, Button, Space, Popconfirm, message, Tag, DatePicker, Input, Modal, Select } from 'antd';
import { SearchOutlined, PlusOutlined, EditOutlined, DeleteOutlined, EyeOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import { productApi } from '../../services/api';
import { apiClient } from '../../services/apiClient';
import { merchantApi } from '../../services/merchantApi';

const { RangePicker } = DatePicker;
const { TextArea } = Input;

interface Product {
  id: number;
  title: string;
  price_min: string;
  price_max: string;
  stock: number;
  material_type: string;
  material_type_display: string;
  has_specs: boolean;
  is_featured: boolean;
  listing_status?: 'on_sale' | 'off_sale' | null;
  merchant_id?: number | null;
  merchant_name?: string | null;
  status: string;
  created_at: string;
  updated_at: string;
}

const ProductList: React.FC = () => {
  const navigate = useNavigate();
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({
    current: 1,
    pageSize: 10,
    total: 0,
  });
  const [filters, setFilters] = useState({
    title: '',
    status: '',
    merchantId: '',
    minPrice: '',
    maxPrice: '',
    startDate: '',
    endDate: '',
  });

  // Batch operation state
  const [selectedRowKeys, setSelectedRowKeys] = useState<React.Key[]>([]);
  const [batchModalVisible, setBatchModalVisible] = useState(false);
  const [batchExecuting, setBatchExecuting] = useState(false);
  const [batchForm, setBatchForm] = useState({
    operation_type: 'disable',
    description: '',
  });

  // 入驻商归属（D8）
  const [merchants, setMerchants] = useState<{ id: number; name: string }[]>([]);
  const [assignModalVisible, setAssignModalVisible] = useState(false);
  const [assignMerchantId, setAssignMerchantId] = useState<number | null>(null);
  const [assigning, setAssigning] = useState(false);

  useEffect(() => {
    const loadMerchants = async () => {
      try {
        const res = await merchantApi.list({ status: 'approved', page_size: 100 });
        setMerchants(res?.data?.results ?? []);
      } catch { /* 无入驻商时下拉为空 */ }
    };
    loadMerchants();
  }, []);

  // 获取产品列表
  const fetchProducts = async (page = 1, pageSize = 10) => {
    setLoading(true);
    try {
      const params: any = {
        page,
        page_size: pageSize,
      };
      
      if (filters.title) params.title = filters.title;
      if (filters.status) params.status = filters.status;
      if (filters.merchantId) params.merchant_id = filters.merchantId;
      if (filters.minPrice) params.min_price = filters.minPrice;
      if (filters.maxPrice) params.max_price = filters.maxPrice;
      if (filters.startDate) params.start_date = filters.startDate;
      if (filters.endDate) params.end_date = filters.endDate;
      
      const response = await productApi.list(params);
      setProducts(Array.isArray(response.data) ? response.data : response.data?.results ?? []);
      setPagination({
        current: page,
        pageSize,
        total: response.data?.count ?? response.data?.length ?? 0,
      });
    } catch (error) {
      console.error('获取产品列表失败:', error);
      message.error('获取产品列表失败');
    } finally {
      setLoading(false);
    }
  };

  // 删除产品
  const handleDelete = async (id: number) => {
    try {
      await productApi.delete(id);
      message.success('产品删除成功');
      fetchProducts(pagination.current, pagination.pageSize);
    } catch (error) {
      console.error('删除产品失败:', error);
      message.error('删除产品失败');
    }
  };

  // 商城上架/下架
  const handleShelf = async (record: Product, onSale: boolean) => {
    try {
      if (onSale) {
        await productApi.shelfOnSale(record.id);
        message.success('商品已在商城上架');
      } else {
        await productApi.shelfOffSale(record.id);
        message.success('商品已从商城下架');
      }
      fetchProducts(pagination.current, pagination.pageSize);
    } catch (error: any) {
      message.error(error?.message || (onSale ? '上架失败' : '下架失败'));
    }
  };

  // 搜索处理
  const handleSearch = () => {
    fetchProducts(1, pagination.pageSize);
  };

  // 重置搜索
  const handleReset = () => {
    setFilters({
      title: '',
      status: '',
      merchantId: '',
      minPrice: '',
      maxPrice: '',
      startDate: '',
      endDate: '',
    });
    fetchProducts(1, pagination.pageSize);
  };

  // Batch operation handlers
  const handleBatchAction = () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请选择要操作的商品');
      return;
    }
    setBatchModalVisible(true);
  };

  const executeBatch = async () => {
    if (!batchForm.operation_type) {
      message.error('请选择操作类型');
      return;
    }
    setBatchExecuting(true);
    try {
      const res = await apiClient.post('/batch/batch-execute/', {
        operation_type: batchForm.operation_type,
        model_name: 'products',
        object_ids: selectedRowKeys.map(Number),
        description: batchForm.description || `批量${batchForm.operation_type} ${selectedRowKeys.length} 个商品`,
      });
      const result = res.data;
      message.success(`批量操作完成：成功 ${result.success}，失败 ${result.failed}`);
      setSelectedRowKeys([]);
      setBatchModalVisible(false);
      setBatchForm({ operation_type: 'disable', description: '' });
      fetchProducts(pagination.current, pagination.pageSize);
    } catch (err: any) {
      message.error(err?.response?.data?.error || '批量操作失败');
    } finally {
      setBatchExecuting(false);
    }
  };

  // 分页变化
  const handleTableChange = (pagination: any) => {
    fetchProducts(pagination.current, pagination.pageSize);
  };

  // 批量分配入驻商归属（merchant_id=null → 自营）
  const openAssignModal = () => {
    if (selectedRowKeys.length === 0) {
      message.warning('请选择要操作的商品');
      return;
    }
    setAssignMerchantId(null);
    setAssignModalVisible(true);
  };

  const executeAssign = async () => {
    setAssigning(true);
    try {
      const res = await merchantApi.assignProducts({
        product_ids: selectedRowKeys.map(Number),
        merchant_id: assignMerchantId,
      });
      message.success(res?.data?.message || `已更新 ${selectedRowKeys.length} 个商品的归属`);
      setSelectedRowKeys([]);
      setAssignModalVisible(false);
      fetchProducts(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '分配失败');
    } finally {
      setAssigning(false);
    }
  };

  // 状态标签
  const getStatusTag = (status: string) => {
    switch (status) {
      case 'published':
        return <Tag color="green">已发布</Tag>;
      case 'draft':
        return <Tag color="blue">草稿</Tag>;
      case 'archived':
        return <Tag color="red">已归档</Tag>;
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
      render: (text: string, record: Product) => (
        <a onClick={() => navigate(`/products/${record.id}`)}>{text}</a>
      ),
    },
    {
      title: '物料类型',
      dataIndex: 'material_type_display',
      key: 'material_type',
      render: (text: string, record: Product) => (
        <Tag color={record.material_type === 'finished' ? 'blue' : record.material_type === 'semi' ? 'orange' : 'default'}>
          {text || record.material_type}
        </Tag>
      ),
    },
    {
      title: '价格',
      dataIndex: 'price_min',
      key: 'price',
      render: (priceMin: string, record: Product) => {
        const min = Number(priceMin || 0);
        const max = Number(record.price_max || 0);
        if (max > min) {
          return <span style={{ fontWeight: 'bold' }}>¥{min.toFixed(2)} ~ ¥{max.toFixed(2)}</span>;
        }
        return <span style={{ fontWeight: 'bold' }}>¥{min.toFixed(2)}</span>;
      },
    },
    {
      title: '库存',
      dataIndex: 'stock',
      key: 'stock',
      render: (stock: number) => (
        <Tag color={stock > 0 ? 'success' : 'error'}>
          {stock > 0 ? `${stock}件` : '缺货'}
        </Tag>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: getStatusTag,
    },
    {
      title: '商城状态',
      dataIndex: 'listing_status',
      key: 'listing_status',
      render: (status: string | null) => {
        if (status === 'on_sale') return <Tag color="green">在售</Tag>;
        if (status === 'off_sale') return <Tag color="orange">下架</Tag>;
        return <Tag>未知</Tag>;
      },
    },
    {
      title: '推荐',
      dataIndex: 'is_featured',
      key: 'is_featured',
      render: (isFeatured: boolean) => (
        <Tag color={isFeatured ? 'purple' : 'default'}>
          {isFeatured ? '是' : '否'}
        </Tag>
      ),
    },
    {
      title: '入驻商',
      dataIndex: 'merchant_name',
      key: 'merchant_name',
      render: (name: string | null) => (name ? <Tag color="blue">{name}</Tag> : <Tag>自营</Tag>),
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
      render: (_: any, record: Product) => (
        <Space size="middle">
          <Button
            icon={<EyeOutlined />}
            size="small"
            onClick={() => navigate(`/products/${record.id}`)}
          >
            详情
          </Button>
          <Button 
            icon={<EditOutlined />} 
            size="small"
            onClick={() => navigate(`/products/${record.id}/edit`)}
          >
            编辑
          </Button>
          {record.listing_status !== 'on_sale' && record.status === 'published' && (
            <Button size="small" type="primary" ghost onClick={() => handleShelf(record, true)}>
              上架
            </Button>
          )}
          {record.listing_status === 'on_sale' && (
            <Button size="small" danger onClick={() => handleShelf(record, false)}>
              下架
            </Button>
          )}
          <Popconfirm
            title="确定要删除此产品吗？"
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
    fetchProducts();
  }, []);

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2>产品管理</h2>
        <Button 
          type="primary" 
          icon={<PlusOutlined />}
          onClick={() => navigate('/products/create')}
        >
          新建产品
        </Button>
      </div>

      {/* 搜索区域 */}
      <div style={{ background: '#f5f5f5', padding: 16, borderRadius: 4, marginBottom: 16 }}>
        <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>标题:</span>
            <Input
              value={filters.title}
              onChange={(e) => setFilters({...filters, title: e.target.value})}
              placeholder="请输入标题"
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
              <option value="published">已发布</option>
              <option value="draft">草稿</option>
              <option value="archived">已归档</option>
            </select>
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>入驻商:</span>
            <Select
              value={filters.merchantId || undefined}
              onChange={(v) => setFilters({ ...filters, merchantId: v || '' })}
              style={{ width: 160 }}
              placeholder="全部"
              allowClear
              options={[
                { value: 'self', label: '自营' },
                ...merchants.map(m => ({ value: String(m.id), label: m.name })),
              ]}
            />
          </div>
          <div style={{ display: 'flex', alignItems: 'center' }}>
            <span style={{ marginRight: 8 }}>价格范围:</span>
            <Space.Compact>
              <Input
                value={filters.minPrice}
                onChange={(e) => setFilters({...filters, minPrice: e.target.value})}
                placeholder="最低价"
                style={{ width: 100 }}
                type="number"
              />
              <Input
                value={filters.maxPrice}
                onChange={(e) => setFilters({...filters, maxPrice: e.target.value})}
                placeholder="最高价"
                style={{ width: 100 }}
                type="number"
              />
            </Space.Compact>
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

      {/* 产品列表 */}
      {selectedRowKeys.length > 0 && (
        <div style={{ marginBottom: 16, padding: '12px 16px', backgroundColor: '#e6f7ff', borderRadius: 4, display: 'flex', alignItems: 'center', gap: 12 }}>
          <span>已选择 <strong>{selectedRowKeys.length}</strong> 项</span>
          <Button type="primary" size="small" onClick={openAssignModal}>
            分配入驻商
          </Button>
          <Button type="primary" danger size="small" onClick={handleBatchAction}>
            批量操作
          </Button>
          <Button size="small" onClick={() => setSelectedRowKeys([])}>取消选择</Button>
        </div>
      )}

      <Table
        columns={columns}
        dataSource={products}
        loading={loading}
        pagination={{
          current: pagination.current,
          pageSize: pagination.pageSize,
          total: pagination.total,
          showTotal: (total: number) => `共 ${total} 条`,
        }}
        onChange={handleTableChange}
        rowKey="id"
        rowSelection={{
          selectedRowKeys,
          onChange: (keys: React.Key[]) => setSelectedRowKeys(keys),
        }}
      />

      {/* 分配入驻商 Modal */}
      <Modal
        title="分配入驻商归属"
        open={assignModalVisible}
        onOk={executeAssign}
        onCancel={() => setAssignModalVisible(false)}
        confirmLoading={assigning}
        okText="确定"
        cancelText="取消"
      >
        <div style={{ marginTop: 16 }}>
          <p>将对 <strong>{selectedRowKeys.length}</strong> 个商品设置归属（归属唯一来源为商城 listing）</p>
          <div>
            <label style={{ display: 'block', marginBottom: 8 }}>入驻商：</label>
            <Select
              value={assignMerchantId ?? 'self'}
              onChange={(v) => setAssignMerchantId(v === 'self' ? null : Number(v))}
              style={{ width: '100%' }}
              options={[
                { value: 'self', label: '自营（不归属入驻商）' },
                ...merchants.map(m => ({ value: String(m.id), label: m.name })),
              ]}
            />
          </div>
        </div>
      </Modal>

      {/* Batch Operation Modal */}
      <Modal
        title="批量操作"
        open={batchModalVisible}
        onOk={executeBatch}
        onCancel={() => { setBatchModalVisible(false); setBatchForm({ operation_type: 'disable', description: '' }); }}
        confirmLoading={batchExecuting}
        okText="执行"
        cancelText="取消"
      >
        <div style={{ marginTop: 16 }}>
          <p>将对 <strong>{selectedRowKeys.length}</strong> 个商品执行批量操作</p>
          <div style={{ marginBottom: 16 }}>
            <label style={{ display: 'block', marginBottom: 8 }}>操作类型：</label>
            <Select
              value={batchForm.operation_type}
              onChange={(val) => setBatchForm({ ...batchForm, operation_type: val })}
              style={{ width: '100%' }}
            >
              <Select.Option value="delete">删除</Select.Option>
              <Select.Option value="enable">启用（发布）</Select.Option>
              <Select.Option value="disable">禁用（归档）</Select.Option>
            </Select>
          </div>
          <div>
            <label style={{ display: 'block', marginBottom: 8 }}>描述（可选）：</label>
            <TextArea
              rows={2}
              value={batchForm.description}
              onChange={(e) => setBatchForm({ ...batchForm, description: e.target.value })}
              placeholder="说明此操作的目的"
            />
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default ProductList;