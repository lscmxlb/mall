import React, { useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Select, Space, Switch,
  Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, useOptions, usePagedList } from './shared';

const splitCities = (value?: string): string[] =>
  (value || '')
    .split(/[,，\s]+/)
    .map((item) => item.trim())
    .filter(Boolean);

const RegionTab: React.FC = () => {
  const [editing, setEditing] = useState<any>(null);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [form] = Form.useForm();
  const stores = useOptions('/store/admin/list/');
  const list = usePagedList((query) => apiClient.get('/regions/', query), filters, reloadToken);

  const submit = async () => {
    const values = await form.validateFields();
    const payload = { ...values, cities: splitCities(values.cities_text) };
    delete payload.cities_text;
    try {
      if (editing?.id) {
        await apiClient.put(`/regions/${editing.id}/`, payload);
      } else {
        await apiClient.post('/regions/', payload);
      }
      message.success('区域已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const openEdit = (row: any) => {
    setEditing(row || {});
    form.resetFields();
    if (row) {
      form.setFieldsValue({
        ...row,
        cities_text: (row.cities || []).join(','),
      });
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    {
      title: '地区名', dataIndex: 'name', width: 160,
      render: (v: string, row: any) => (
        <Space>
          {v}
          {row.is_default ? <Tag color="blue">默认</Tag> : null}
        </Space>
      ),
    },
    { title: '编码', dataIndex: 'code', width: 120 },
    {
      title: '覆盖城市', dataIndex: 'cities', width: 240,
      render: (v: string[]) => (v || []).join('、') || '-',
    },
    { title: '默认门店', dataIndex: 'default_store', width: 110 },
    {
      title: '银盛分账', dataIndex: 'split_open', width: 100,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '已启用' : '未启用'}</Tag>,
    },
    { title: '商户号', dataIndex: 'ysepay_merc_id', width: 160, ellipsis: true },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button type="link" size="small" onClick={() => openEdit(row)}>编辑</Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="地区名 / 编码"
          onSearch={(value) => setFilters({ keyword: value })}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => openEdit(null)}>新增地区</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1250 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={editing?.id ? '编辑地区' : '新增地区'}
        open={!!editing}
        width={640}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: true, is_default: false, split_open: false }}>
          <Form.Item name="name" label="地区名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="地区编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="cities_text" label="覆盖城市（逗号分隔）">
            <Input placeholder="深圳市,东莞市" />
          </Form.Item>
          <Form.Item name="default_store" label="默认门店">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={stores.map((row: any) => ({ value: row.id, label: row.name }))}
            />
          </Form.Item>
          <Form.Item name="is_default" label="设为默认地区" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="split_account_id" label="收款主体 ID">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="deposit_custodian_account_id" label="押金代管主体 ID">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="split_open" label="启用银盛分账" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="ysepay_merc_id" label="银盛商户号">
            <Input allowClear />
          </Form.Item>
          <Form.Item name="split_fee_merc_id" label="手续费主体商户号">
            <Input allowClear />
          </Form.Item>
          <Form.Item name="remark" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const RegionStoreTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [editing, setEditing] = useState<any>(null);
  const [reloadToken, setReloadToken] = useState(0);
  const [form] = Form.useForm();
  const regions = useOptions('/regions/');
  const stores = useOptions('/store/admin/list/');
  const list = usePagedList(
    (query) => apiClient.get('/regions/stores/', query),
    filters,
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/regions/stores/${editing.id}/`, values);
      } else {
        await apiClient.post('/regions/stores/', values);
      }
      message.success('区域门店已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '地区', dataIndex: 'region', width: 100 },
    { title: '门店', dataIndex: 'store_name', width: 200 },
    {
      title: '地区默认门店', dataIndex: 'is_default', width: 130,
      render: (v: boolean) => (v ? <Tag color="blue">是</Tag> : '-'),
    },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    { title: '排序', dataIndex: 'sort_order', width: 80 },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => { setEditing(row); form.setFieldsValue(row); }}
        >
          编辑
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          style={{ width: 180 }}
          placeholder="按地区筛选"
          value={filters.region}
          onChange={(value) => setFilters((prev) => ({ ...prev, region: value }))}
          options={regions.map((row: any) => ({ value: row.id, label: row.name }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增区域门店</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={false}
      />

      <Modal
        title={editing?.id ? '编辑区域门店' : '新增区域门店'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: true, is_default: false, sort_order: 0 }}>
          <Form.Item name="region" label="地区" rules={[{ required: true }]}>
            <Select options={regions.map((row: any) => ({ value: row.id, label: row.name }))} />
          </Form.Item>
          <Form.Item name="store" label="门店" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={stores.map((row: any) => ({ value: row.id, label: row.name }))}
            />
          </Form.Item>
          <Form.Item name="is_default" label="地区默认门店" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const RegionPriceTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [editing, setEditing] = useState<any>(null);
  const [reloadToken, setReloadToken] = useState(0);
  const [form] = Form.useForm();
  const regions = useOptions('/regions/');
  const products = useOptions('/products/');
  const list = usePagedList(
    (query) => apiClient.get('/regions/products/', query),
    filters,
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/regions/products/${editing.id}/`, values);
      } else {
        await apiClient.post('/regions/products/', values);
      }
      message.success('区域价已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '地区', dataIndex: 'region', width: 100 },
    { title: '商品', dataIndex: 'product_name', width: 220 },
    {
      title: '可选', dataIndex: 'is_available', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '上架' : '下架'}</Tag>,
    },
    {
      title: '地区价', dataIndex: 'price_override', width: 120,
      render: (v: any) => (v === null || v === undefined ? '-' : amountText(v)),
    },
    { title: '排序', dataIndex: 'sort_order', width: 80 },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => { setEditing(row); form.setFieldsValue(row); }}
        >
          编辑
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          style={{ width: 180 }}
          placeholder="按地区筛选"
          value={filters.region}
          onChange={(value) => setFilters((prev) => ({ ...prev, region: value }))}
          options={regions.map((row: any) => ({ value: row.id, label: row.name }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增区域价</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        pagination={false}
      />

      <Modal
        title={editing?.id ? '编辑区域价' : '新增区域价'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ is_available: true, sort_order: 0 }}>
          <Form.Item name="region" label="地区" rules={[{ required: true }]}>
            <Select options={regions.map((row: any) => ({ value: row.id, label: row.name }))} />
          </Form.Item>
          <Form.Item name="product" label="商品" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={products.map((row: any) => ({ value: row.id, label: row.title }))}
            />
          </Form.Item>
          <Form.Item name="price_override" label="地区价（留空沿用商品价）">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_available" label="该地区可售" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WaterRegions: React.FC = () => (
  <Card title="区域网点与区域价" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'regions', label: '运营地区', children: <RegionTab /> },
        { key: 'stores', label: '区域门店', children: <RegionStoreTab /> },
        { key: 'products', label: '区域商品价', children: <RegionPriceTab /> },
      ]}
    />
  </Card>
);

export default WaterRegions;