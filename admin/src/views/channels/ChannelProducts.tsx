import React, { useState, useEffect, useRef } from 'react';
import { Table, Button, Space, message, Tag, Select, Input, Image, Popconfirm, Modal } from 'antd';
import { ArrowUpOutlined, ArrowDownOutlined, CloudUploadOutlined } from '@ant-design/icons';
import { productApi } from '../../services/api';
import { hasPermissionKey } from '../../utils/permissions';

export interface ChannelProductsApi {
  listings: (params?: Record<string, any>) => Promise<any>;
  sync: (productId: number) => Promise<any>;
  onSale: (productId: number) => Promise<any>;
  offSale: (productId: number) => Promise<any>;
}

interface ChannelProductsProps {
  /** 渠道展示名（抖音 / 视频号 / 小红书） */
  label: string;
  /** 权限键前缀：media:douyin / media:wechat_channels / media:xiaohongshu */
  permissionPrefix: string;
  api: ChannelProductsApi;
}

const statusLabels: Record<string, string> = { on_sale: '在售', off_sale: '下架' };
const externalStatusLabels: Record<string, string> = {
  approved: '已审核', on_sale: '在售', off_sale: '下架', rejected: '未通过',
};

/** 自媒体渠道商品管理（P4-7/D15）：三渠道复用同一页面，仅渠道名与接口不同。 */
const ChannelProducts: React.FC<ChannelProductsProps> = ({ label, permissionPrefix, api }) => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ status: '', synced: '', search: '' });

  const [modalOpen, setModalOpen] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [productOptions, setProductOptions] = useState<any[]>([]);
  const [productSearching, setProductSearching] = useState(false);
  const [selectedProductId, setSelectedProductId] = useState<number | undefined>(undefined);
  const searchTimer = useRef<any>(null);

  const canSync = hasPermissionKey(`${permissionPrefix}:sync`);
  const canShelf = hasPermissionKey(`${permissionPrefix}:shelf`);

  const fetchData = async (page = 1, pageSize = 10, override?: typeof filters) => {
    const f = override ?? filters;
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (f.status) params.status = f.status;
      if (f.synced) params.synced = f.synced;
      if (f.search) params.search = f.search;
      const res = await api.listings(params);
      const payload = res?.data ?? res;
      setData(Array.isArray(payload?.results) ? payload.results : []);
      setPagination({ current: page, pageSize, total: payload?.count ?? 0 });
    } catch (e: any) {
      message.error(e?.message || `获取${label}商品列表失败`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const searchProducts = async (kw: string) => {
    setProductSearching(true);
    try {
      const res = await productApi.list({ q: kw || '', page_size: 20, status: 'published' });
      const payload = res?.data ?? res;
      const list = Array.isArray(payload?.results) ? payload.results : [];
      setProductOptions(list.map((p: any) => ({ label: p.title, value: p.id })));
    } catch {
      setProductOptions([]);
    } finally {
      setProductSearching(false);
    }
  };

  const openSyncModal = () => {
    setSelectedProductId(undefined);
    setModalOpen(true);
    searchProducts('');
  };

  const handleProductSearch = (kw: string) => {
    clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => searchProducts(kw), 300);
  };

  const handleSync = async () => {
    if (!selectedProductId) {
      message.warning('请选择要同步的商品');
      return;
    }
    setSyncing(true);
    try {
      await api.sync(selectedProductId);
      message.success(`商品已同步到${label}`);
      setModalOpen(false);
      fetchData(1, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '同步失败');
    } finally {
      setSyncing(false);
    }
  };

  const handleShelf = async (productId: number, status: 'on_sale' | 'off_sale') => {
    try {
      if (status === 'on_sale') {
        await api.onSale(productId);
        message.success(`商品已在${label}上架`);
      } else {
        await api.offSale(productId);
        message.success(`商品已在${label}下架`);
      }
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    {
      title: '商品', key: 'product',
      render: (_: any, r: any) => (
        <Space>
          {r.image_url && <Image src={r.image_url} width={40} height={40} style={{ objectFit: 'cover' }} />}
          <Space direction="vertical" size={0}>
            <span>{r.product_title}</span>
            <span style={{ color: '#999', fontSize: 12 }}>SPU #{r.product_id}</span>
          </Space>
        </Space>
      ),
    },
    {
      title: '价格', dataIndex: 'price_min', key: 'price_min', width: 100,
      render: (v: any) => (v === null || v === undefined ? '-' : `¥${v}`),
    },
    {
      title: `${label}商品ID`, dataIndex: 'external_id', key: 'external_id', width: 170,
      render: (v: string) => v || <Tag>未同步</Tag>,
    },
    {
      title: '平台状态', dataIndex: 'external_status', key: 'external_status', width: 90,
      render: (v: string) => (v ? <Tag color="blue">{externalStatusLabels[v] || v}</Tag> : '-'),
    },
    {
      title: '本地状态', dataIndex: 'status', key: 'status', width: 90,
      render: (v: string) => <Tag color={v === 'on_sale' ? 'green' : 'default'}>{statusLabels[v] || v}</Tag>,
    },
    {
      title: '最近同步', dataIndex: 'last_synced_at', key: 'last_synced_at', width: 160,
      render: (v: string) => (v ? new Date(v).toLocaleString() : '-'),
    },
    { title: '同步信息', dataIndex: 'sync_message', key: 'sync_message', ellipsis: true },
    {
      title: '操作', key: 'action', width: 120,
      render: (_: any, r: any) => {
        if (!canShelf) return <span style={{ color: '#999' }}>-</span>;
        if (!r.external_id) return <span style={{ color: '#999' }}>待同步</span>;
        if (r.status === 'on_sale') {
          return (
            <Popconfirm title={`确定在${label}下架此商品？`} onConfirm={() => handleShelf(r.product_id, 'off_sale')}>
              <Button type="link" size="small" icon={<ArrowDownOutlined />}>下架</Button>
            </Popconfirm>
          );
        }
        return (
          <Popconfirm title={`确定在${label}上架此商品？`} onConfirm={() => handleShelf(r.product_id, 'on_sale')}>
            <Button type="link" size="small" icon={<ArrowUpOutlined />}>上架</Button>
          </Popconfirm>
        );
      },
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <Space wrap>
          <span>{label}商品</span>
          <Select style={{ width: 120 }} placeholder="本地状态" allowClear value={filters.status || undefined}
            onChange={v => { const next = { ...filters, status: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="on_sale">在售</Select.Option>
            <Select.Option value="off_sale">下架</Select.Option>
          </Select>
          <Select style={{ width: 120 }} placeholder="同步状态" allowClear value={filters.synced || undefined}
            onChange={v => { const next = { ...filters, synced: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="1">已同步</Select.Option>
            <Select.Option value="0">未同步</Select.Option>
          </Select>
          <Input.Search style={{ width: 200 }} placeholder="商品名称" allowClear
            onSearch={v => { const next = { ...filters, search: v }; setFilters(next); fetchData(1, pagination.pageSize, next); }} />
        </Space>
        {canSync && (
          <Button type="primary" icon={<CloudUploadOutlined />} onClick={openSyncModal}>
            同步商品
          </Button>
        )}
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />

      <Modal title={`同步商品到${label}`} open={modalOpen} onOk={handleSync}
        confirmLoading={syncing} onCancel={() => setModalOpen(false)} okText="同步" destroyOnClose>
        <Select
          showSearch
          style={{ width: '100%' }}
          placeholder="搜索并选择已发布商品"
          value={selectedProductId}
          options={productOptions}
          loading={productSearching}
          filterOption={false}
          onSearch={handleProductSearch}
          onChange={(v: number) => setSelectedProductId(v)}
        />
        <div style={{ color: '#999', fontSize: 12, marginTop: 8 }}>
          仅列出已发布商品；同步后在列表中可进行上架/下架操作（需先在平台控制台开通{label}插件）。
        </div>
      </Modal>
    </div>
  );
};

export default ChannelProducts;