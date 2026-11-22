import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, message, Popconfirm, Tag, Select, Switch, Tabs, Space, Image } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { storeApi } from '../../services/api';

const { Option } = Select;

const STORE_STATUS_MAP: Record<string, string> = { open: '营业中', closed: '已停业', maintenance: '装修中' };
const STORE_STATUS_COLOR: Record<string, string> = { open: 'green', closed: 'red', maintenance: 'orange' };
const ORDER_STATUS_MAP: Record<string, string> = {
  pending: '待支付',
  confirmed: '已确认',
  shipped: '待自提',
  delivered: '已完成',
  cancelled: '已取消',
  refunded: '已退款',
};
const PICKUP_STATUS_MAP: Record<string, string> = {
  pending: '待备货',
  ready: '待自提',
  picked_up: '已自提',
  cancelled: '已取消',
};
const PICKUP_STATUS_COLOR: Record<string, string> = {
  pending: 'orange',
  ready: 'blue',
  picked_up: 'green',
  cancelled: 'default',
};

// ========== 门店档案 ==========

const StoreTab: React.FC<{ stores: any[]; reloadStores: () => void }> = ({ stores, reloadStores }) => {
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editingItem, setEditingItem] = useState<any>(null);
  const [form] = Form.useForm();

  useEffect(() => { setLoading(false); }, [stores]);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    try {
      if (editingItem) {
        await storeApi.update(editingItem.id, values);
        message.success('门店已更新');
      } else {
        await storeApi.create(values);
        message.success('门店已创建');
      }
      setModalVisible(false);
      form.resetFields();
      reloadStores();
    } catch (e) {
      message.error('操作失败');
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await storeApi.delete(id);
      message.success('已删除');
      reloadStores();
    } catch (e) {
      message.error('删除失败');
    }
  };

  const columns = [
    { title: '门店名称', dataIndex: 'name', key: 'name' },
    { title: '编码', dataIndex: 'code', key: 'code' },
    { title: '电话', dataIndex: 'phone', key: 'phone' },
    { title: '地址', dataIndex: 'address', key: 'address', ellipsis: true, render: (_: any, r: any) => `${r.province}${r.city}${r.district}${r.address}` },
    { title: '营业状态', dataIndex: 'status', key: 'status', render: (v: string) => <Tag color={STORE_STATUS_COLOR[v]}>{STORE_STATUS_MAP[v] || v}</Tag> },
    { title: '自提', dataIndex: 'is_pickup_point', key: 'is_pickup_point', render: (v: boolean) => v ? <Tag color="blue">支持</Tag> : '不支持' },
    {
      title: '操作', key: 'action',
      render: (_: any, record: any) => (
        <>
          <Button type="link" icon={<EditOutlined />} onClick={() => { setEditingItem(record); form.setFieldsValue(record); setModalVisible(true); }} />
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(record.id)}>
            <Button type="link" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={reloadStores}>刷新</Button>
        </Space>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingItem(null); form.resetFields(); setModalVisible(true); }}>
          新增门店
        </Button>
      </div>
      <Table columns={columns} dataSource={stores} rowKey="id" loading={loading} />
      <Modal title={editingItem ? '编辑门店' : '新增门店'} open={modalVisible} onOk={handleSubmit} onCancel={() => setModalVisible(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="门店名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="code" label="门店编码" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="phone" label="联系电话" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="province" label="省份" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="city" label="城市" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="district" label="区县" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="address" label="详细地址" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="business_hours" label="营业时间" initialValue="09:00-21:00"><Input /></Form.Item>
          <Form.Item name="status" label="营业状态" initialValue="open">
            <Select><Option value="open">营业中</Option><Option value="closed">已停业</Option><Option value="maintenance">装修中</Option></Select>
          </Form.Item>
          <Form.Item name="manager" label="店长"><Input /></Form.Item>
          <Form.Item name="is_pickup_point" label="支持自提" valuePropName="checked" initialValue={true}><Switch /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

// ========== 门店商品（StoreListing） ==========

const StoreProductsTab: React.FC<{ stores: any[] }> = ({ stores }) => {
  const [storeId, setStoreId] = useState<number | undefined>(stores[0]?.id);
  const [keyword, setKeyword] = useState('');
  const [listingStatus, setListingStatus] = useState<string | undefined>();
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (storeId === undefined && stores.length) setStoreId(stores[0].id);
  }, [stores]);

  const fetchData = async (targetStoreId = storeId) => {
    if (!targetStoreId) return;
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (keyword) params.keyword = keyword;
      if (listingStatus) params.listing_status = listingStatus;
      const res = await storeApi.adminProducts(targetStoreId, params);
      setRows(res.data?.results || []);
    } catch (e) {
      message.error('加载门店商品失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, [storeId]);

  const handleToggle = async (record: any, checked: boolean) => {
    if (!storeId) return;
    try {
      await storeApi.toggleListing(storeId, {
        product_id: record.product_id,
        status: checked ? 'on_sale' : 'off_sale',
      });
      message.success(checked ? '已上架到门店' : '已从门店下架');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns = [
    {
      title: '商品', key: 'title',
      render: (_: any, r: any) => (
        <Space>
          {r.featured_image?.url && (
            <Image src={r.featured_image.url} width={40} height={40} style={{ objectFit: 'cover' }} />
          )}
          <span>{r.title}</span>
        </Space>
      ),
    },
    {
      title: '价格', key: 'price',
      render: (_: any, r: any) => {
        const min = Number(r.price_min);
        const max = Number(r.price_max);
        return min === max ? `¥${min.toFixed(2)}` : `¥${min.toFixed(2)} ~ ¥${max.toFixed(2)}`;
      },
    },
    { title: '可售库存', dataIndex: 'stock', key: 'stock' },
    {
      title: '门店状态', dataIndex: 'listing_status', key: 'listing_status',
      render: (v: string) =>
        v === 'on_sale' ? <Tag color="green">在售</Tag> : v === 'off_sale' ? <Tag>已下架</Tag> : <Tag color="default">未上架</Tag>,
    },
    {
      title: '上架', key: 'toggle',
      render: (_: any, r: any) => (
        <Switch
          checked={r.listing_status === 'on_sale'}
          checkedChildren="在售"
          unCheckedChildren="下架"
          onChange={(checked) => handleToggle(r, checked)}
        />
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 220 }}
          placeholder="选择门店"
          value={storeId}
          onChange={(v) => setStoreId(v)}
        >
          {stores.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
        </Select>
        <Input.Search
          style={{ width: 220 }}
          placeholder="商品名称 / SKU 编码"
          allowClear
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => fetchData()}
        />
        <Select
          style={{ width: 160 }}
          placeholder="上架状态"
          allowClear
          value={listingStatus}
          onChange={(v) => setListingStatus(v)}
        >
          <Option value="on_sale">在售</Option>
          <Option value="off_sale">未上架</Option>
        </Select>
        <Button type="primary" onClick={() => fetchData()}>查询</Button>
      </Space>
      <Table columns={columns} dataSource={rows} rowKey="product_id" loading={loading} size="middle" />
      {!stores.length && <div style={{ color: '#999' }}>请先在「门店档案」建门店</div>}
    </div>
  );
};

// ========== 门店订单（自提核销） ==========

const StoreOrdersTab: React.FC<{ stores: any[] }> = ({ stores }) => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<{ store?: number; status?: string; pickup_status?: string; keyword?: string }>({});

  const fetchData = async (p = page, ps = pageSize, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: ps };
      if (f.store) params.store = f.store;
      if (f.status) params.status = f.status;
      if (f.pickup_status) params.pickup_status = f.pickup_status;
      if (f.keyword) params.keyword = f.keyword;
      const res = await storeApi.adminOrders(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
    } catch (e) {
      message.error('加载门店订单失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(1, pageSize, filters); setPage(1); }, [filters]);

  const handleReady = async (record: any) => {
    try {
      await storeApi.markReady(record.id);
      message.success('备货完成，等待顾客自提');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const handlePickup = async (record: any) => {
    try {
      await storeApi.confirmPickup(record.id);
      message.success('自提核销成功');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns = [
    { title: '订单号', dataIndex: 'order_number', key: 'order_number' },
    { title: '门店', dataIndex: 'store_name', key: 'store_name' },
    {
      title: '自提码', dataIndex: 'pickup_code', key: 'pickup_code',
      render: (v: string, r: any) => (
        <span style={{ fontWeight: r.pickup_status === 'ready' ? 600 : 400, fontFamily: 'monospace' }}>{v}</span>
      ),
    },
    {
      title: '订单状态', dataIndex: 'status', key: 'status',
      render: (v: string) => <Tag>{ORDER_STATUS_MAP[v] || v}</Tag>,
    },
    {
      title: '自提状态', dataIndex: 'pickup_status', key: 'pickup_status',
      render: (v: string) => <Tag color={PICKUP_STATUS_COLOR[v]}>{PICKUP_STATUS_MAP[v] || v}</Tag>,
    },
    {
      title: '金额', dataIndex: 'final_amount', key: 'final_amount',
      render: (v: string) => `¥${Number(v).toFixed(2)}`,
    },
    { title: '联系人', key: 'contact', render: (_: any, r: any) => `${r.contact_name || ''} ${r.contact_phone || ''}` },
    {
      title: '下单时间', dataIndex: 'created_at', key: 'created_at', width: 160,
      render: (v: string) => (v || '').replace('T', ' ').slice(0, 16),
    },
    {
      title: '操作', key: 'action', width: 180,
      render: (_: any, r: any) => (
        <Space>
          {r.pickup_status === 'pending' && r.status === 'confirmed' && (
            <Popconfirm title="确认备货完成？" onConfirm={() => handleReady(r)}>
              <Button type="link" size="small">备货完成</Button>
            </Popconfirm>
          )}
          {r.pickup_status === 'ready' && (
            <Popconfirm title={`确认核销自提码 ${r.pickup_code}？`} onConfirm={() => handlePickup(r)}>
              <Button type="link" size="small">自提核销</Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 200 }}
          placeholder="全部门店"
          allowClear
          value={filters.store}
          onChange={(v) => setFilters({ ...filters, store: v })}
        >
          {stores.map((s) => <Option key={s.id} value={s.id}>{s.name}</Option>)}
        </Select>
        <Select
          style={{ width: 140 }}
          placeholder="订单状态"
          allowClear
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
        >
          {Object.entries(ORDER_STATUS_MAP).map(([k, label]) => <Option key={k} value={k}>{label}</Option>)}
        </Select>
        <Select
          style={{ width: 140 }}
          placeholder="自提状态"
          allowClear
          value={filters.pickup_status}
          onChange={(v) => setFilters({ ...filters, pickup_status: v })}
        >
          {Object.entries(PICKUP_STATUS_MAP).map(([k, label]) => <Option key={k} value={k}>{label}</Option>)}
        </Select>
        <Input.Search
          style={{ width: 240 }}
          placeholder="订单号 / 自提码 / 手机号"
          allowClear
          onSearch={(v) => setFilters({ ...filters, keyword: v || undefined })}
        />
        <Button icon={<ReloadOutlined />} onClick={() => fetchData()}>刷新</Button>
      </Space>
      <Table
        columns={columns}
        dataSource={rows}
        rowKey="id"
        loading={loading}
        size="middle"
        pagination={{
          current: page,
          pageSize,
          total: count,
          showSizeChanger: true,
          showTotal: (t) => `共 ${t} 条`,
          onChange: (p, ps) => { setPage(p); setPageSize(ps); fetchData(p, ps); },
        }}
      />
    </div>
  );
};

// ========== 页面入口 ==========

const StoreManagement: React.FC = () => {
  const [stores, setStores] = useState<any[]>([]);

  const fetchStores = async () => {
    try {
      const res = await storeApi.listAdmin();
      setStores(res.data?.results || []);
    } catch (e) {
      message.error('加载失败');
    }
  };

  useEffect(() => { fetchStores(); }, []);

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>门店管理</h2>
      <Tabs
        defaultActiveKey="stores"
        items={[
          {
            key: 'stores',
            label: '门店档案',
            children: <StoreTab stores={stores} reloadStores={fetchStores} />,
          },
          {
            key: 'products',
            label: '门店商品',
            children: <StoreProductsTab stores={stores} />,
          },
          {
            key: 'orders',
            label: '门店订单',
            children: <StoreOrdersTab stores={stores} />,
          },
        ]}
      />
    </div>
  );
};

export default StoreManagement;
