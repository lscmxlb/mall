import React, { useState, useEffect } from 'react';
import { Card, Table, Button, Space, Tag, Input, Select, Row, Col, Form } from 'antd';
import { SearchOutlined, FilterOutlined } from '@ant-design/icons';
import { productFilterApi } from '../../services/api';

const { Search } = Input;

const ProductFilter: React.FC = () => {
  const [products, setProducts] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<any>({
    category: undefined,
    brand: undefined,
    price_min: undefined,
    price_max: undefined,
    spec_type: undefined,
    spec_value: undefined,
  });

  const fetchProducts = async (params: any = {}) => {
    setLoading(true);
    try {
      const res = await productFilterApi.list({ ...filters, ...params, page, page_size: 20 });
      setProducts(res.results || []);
      setTotal(res.count || 0);
    } catch { /* silent */ }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchProducts(); }, [page]);

  const handleSearch = () => { setPage(1); fetchProducts({ page: 1 }); };
  const handleReset = () => { setFilters({}); setPage(1); };

  const columns = [
    { title: 'ID', dataIndex: 'id', key: 'id', width: 60 },
    { title: '商品名称', dataIndex: 'title', key: 'title', ellipsis: true },
    { title: '价格', dataIndex: 'price', key: 'price', width: 100, render: (v: string) => `¥${v}` },
    { title: '库存', dataIndex: 'stock', key: 'stock', width: 80 },
    { title: '状态', key: 'status', width: 80, render: (_: any, r: any) => (
      <Tag color={r.is_active ? 'green' : 'red'}>{r.is_active ? '上架' : '下架'}</Tag>
    )},
    { title: '分类', dataIndex: 'category', key: 'category', width: 100 },
    { title: '品牌', dataIndex: 'brand', key: 'brand', width: 100 },
  ];

  return (
    <div>
      <h2><FilterOutlined /> 商品筛选</h2>
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16}>
          <Col span={6}><Form.Item label="分类"><Input value={filters.category} onChange={e => setFilters({ ...filters, category: e.target.value })} placeholder="分类ID" /></Form.Item></Col>
          <Col span={6}><Form.Item label="品牌"><Input value={filters.brand} onChange={e => setFilters({ ...filters, brand: e.target.value })} placeholder="品牌ID" /></Form.Item></Col>
          <Col span={4}><Form.Item label="最低价"><Input type="number" value={filters.price_min} onChange={e => setFilters({ ...filters, price_min: e.target.value })} /></Form.Item></Col>
          <Col span={4}><Form.Item label="最高价"><Input type="number" value={filters.price_max} onChange={e => setFilters({ ...filters, price_max: e.target.value })} /></Form.Item></Col>
          <Col span={4}><Form.Item label=" "><Button type="primary" icon={<SearchOutlined />} onClick={handleSearch}>筛选</Button></Form.Item></Col>
        </Row>
      </Card>
      <Table
        columns={columns}
        dataSource={products}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total, onChange: setPage }}
      />
    </div>
  );
};

export default ProductFilter;
