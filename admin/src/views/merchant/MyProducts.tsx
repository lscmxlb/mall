import React, { useState, useEffect } from 'react';
import { Table, Button, Space, message, Tag, Select, Input, Image, Popconfirm } from 'antd';
import { ArrowUpOutlined, ArrowDownOutlined } from '@ant-design/icons';
import { merchantConsoleApi } from '../../services/merchantConsoleApi';
import { hasPermissionKey } from '../../utils/permissions';

const productStatusLabels: Record<string, string> = { draft: '草稿', published: '已发布', archived: '已归档' };
const listingStatusLabels: Record<string, string> = { on_sale: '在售', off_sale: '已下架' };

const MyProducts: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [pagination, setPagination] = useState({ current: 1, pageSize: 10, total: 0 });
  const [filters, setFilters] = useState({ status: '', listing_status: '', search: '' });

  const canShelf = hasPermissionKey('merchant:product:shelf');

  const fetchData = async (page = 1, pageSize = 10, override?: typeof filters) => {
    const f = override ?? filters;
    setLoading(true);
    try {
      const params: any = { page, page_size: pageSize };
      if (f.status) params.status = f.status;
      if (f.listing_status) params.listing_status = f.listing_status;
      if (f.search) params.search = f.search;
      const res = await merchantConsoleApi.products(params);
      const payload = res?.data ?? res;
      setData(Array.isArray(payload?.results) ? payload.results : []);
      setPagination({ current: page, pageSize, total: payload?.count ?? 0 });
    } catch (e: any) {
      message.error(e?.message || '获取商品列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, []);

  const handleShelf = async (id: number, status: 'on_sale' | 'off_sale') => {
    try {
      await merchantConsoleApi.setShelf(id, status);
      message.success(status === 'on_sale' ? '商品已上架' : '商品已下架');
      fetchData(pagination.current, pagination.pageSize);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    {
      title: '商品', key: 'title',
      render: (_: any, r: any) => (
        <Space>
          {r.featured_image?.url && <Image src={r.featured_image.url} width={40} height={40} style={{ objectFit: 'cover' }} />}
          <span>{r.title}</span>
        </Space>
      ),
    },
    {
      title: '类目', key: 'categories',
      render: (_: any, r: any) => (r.categories?.map((c: any) => c.name).join('、') || '-'),
    },
    {
      title: '价格', key: 'price',
      render: (_: any, r: any) => {
        if (r.price_min === null || r.price_min === undefined) return '-';
        return r.price_min === r.price_max ? `¥${r.price_min}` : `¥${r.price_min} ~ ¥${r.price_max}`;
      },
    },
    { title: '库存', dataIndex: 'stock', key: 'stock', width: 80 },
    {
      title: '商品状态', dataIndex: 'status', key: 'status', width: 90,
      render: (v: string) => <Tag>{productStatusLabels[v] || v}</Tag>,
    },
    {
      title: '上架状态', dataIndex: 'listing_status', key: 'listing_status', width: 90,
      render: (v: string) => v
        ? <Tag color={v === 'on_sale' ? 'green' : 'default'}>{listingStatusLabels[v] || v}</Tag>
        : <Tag>未建 listing</Tag>,
    },
    {
      title: '操作', key: 'action', width: 120,
      render: (_: any, r: any) => {
        if (!canShelf) return <span style={{ color: '#999' }}>-</span>;
        if (r.listing_status === 'on_sale') {
          return (
            <Popconfirm title="确定下架此商品？" onConfirm={() => handleShelf(r.id, 'off_sale')}>
              <Button type="link" size="small" icon={<ArrowDownOutlined />}>下架</Button>
            </Popconfirm>
          );
        }
        return (
          <Popconfirm title="确定上架此商品？" onConfirm={() => handleShelf(r.id, 'on_sale')}>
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
          <span>我的商品</span>
          <Select style={{ width: 120 }} placeholder="商品状态" allowClear value={filters.status || undefined}
            onChange={v => { const next = { ...filters, status: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="draft">草稿</Select.Option>
            <Select.Option value="published">已发布</Select.Option>
            <Select.Option value="archived">已归档</Select.Option>
          </Select>
          <Select style={{ width: 120 }} placeholder="上架状态" allowClear value={filters.listing_status || undefined}
            onChange={v => { const next = { ...filters, listing_status: v || '' }; setFilters(next); fetchData(1, pagination.pageSize, next); }}>
            <Select.Option value="on_sale">在售</Select.Option>
            <Select.Option value="off_sale">已下架</Select.Option>
          </Select>
          <Input.Search style={{ width: 200 }} placeholder="商品名称" allowClear
            onSearch={v => { const next = { ...filters, search: v }; setFilters(next); fetchData(1, pagination.pageSize, next); }} />
        </Space>
      </div>
      <Table columns={columns} dataSource={data} loading={loading} rowKey="id"
        pagination={{ current: pagination.current, pageSize: pagination.pageSize, total: pagination.total, showTotal: (t: number) => `共 ${t} 条`, onChange: (p, ps) => fetchData(p, ps) }} />
    </div>
  );
};

export default MyProducts;
