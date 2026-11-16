import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Switch, Table, Tag, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined, TagsOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { SkuSelect } from '../../views/warehouse/common';
import { PartnerSelect, money, useCurrencies } from '../../components/m3/common';
import { pricingApi } from '../../services/m3Api';
import { uomApi } from '../../services/api';

const LIST_TYPE_OPTIONS = [
  { label: '销售价目表', value: 'sales' },
  { label: '采购价目表', value: 'purchase' },
];

const PRICING_MODE_OPTIONS = [
  { label: '固定价', value: 'fixed' },
  { label: '基准价+升贴水（预留）', value: 'floating' },
  { label: '暂定价（预留）', value: 'pending' },
  { label: '锁价（预留）', value: 'locked' },
];

const PriceListManagement: React.FC = () => {
  const currencies = useCurrencies();
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [schemas, setSchemas] = useState<any[]>([]);

  const [listModal, setListModal] = useState(false);
  const [editingList, setEditingList] = useState<any>(null);
  const [listForm] = Form.useForm();

  const [versionDrawer, setVersionDrawer] = useState(false);
  const [currentList, setCurrentList] = useState<any>(null);
  const [versions, setVersions] = useState<any[]>([]);
  const [versionLoading, setVersionLoading] = useState(false);
  const [versionModal, setVersionModal] = useState(false);
  const [editingVersion, setEditingVersion] = useState<any>(null);
  const [versionForm] = Form.useForm();

  const [priceDrawer, setPriceDrawer] = useState(false);
  const [currentVersion, setCurrentVersion] = useState<any>(null);
  const [prices, setPrices] = useState<any[]>([]);
  const [priceLoading, setPriceLoading] = useState(false);
  const [priceModal, setPriceModal] = useState(false);
  const [editingPrice, setEditingPrice] = useState<any>(null);
  const [priceForm] = Form.useForm();
  const [uoms, setUoms] = useState<any[]>([]);

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await pricingApi.lists(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载价目表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    pricingApi.discountSchemas({ page_size: 200 })
      .then((res: any) => setSchemas(res.data?.results || []))
      .catch(() => {});
    uomApi.list({ is_active: 'true' })
      .then((res: any) => setUoms(res.data?.results || []))
      .catch(() => {});
  }, []);

  const openCreateList = () => {
    setEditingList(null);
    listForm.resetFields();
    listForm.setFieldsValue({ list_type: 'sales', priority: 0, is_active: true });
    setListModal(true);
  };

  const openEditList = (record: any) => {
    setEditingList(record);
    listForm.resetFields();
    listForm.setFieldsValue({ ...record });
    setListModal(true);
  };

  const submitList = async () => {
    const values = await listForm.validateFields();
    try {
      if (editingList) {
        await pricingApi.updateList(editingList.id, values);
        message.success('价目表已更新');
      } else {
        await pricingApi.createList(values);
        message.success('价目表已创建');
      }
      setListModal(false);
      load(editingList ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeList = async (record: any) => {
    try {
      await pricingApi.deleteList(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  // ----- 版本 -----
  const openVersions = async (record: any) => {
    setCurrentList(record);
    setVersionDrawer(true);
    await loadVersions(record.id);
  };

  const loadVersions = async (listId: number) => {
    setVersionLoading(true);
    try {
      const res = await pricingApi.versions(listId, { page_size: 100 });
      setVersions(res.data?.results || res.data || []);
    } catch (e: any) {
      message.error(e?.message || '加载版本失败');
    } finally {
      setVersionLoading(false);
    }
  };

  const openCreateVersion = () => {
    setEditingVersion(null);
    versionForm.resetFields();
    versionForm.setFieldsValue({
      version_no: (versions[0]?.version_no || 0) + 1,
      valid_from: dayjs(),
      pricing_mode: 'fixed',
      is_active: true,
    });
    setVersionModal(true);
  };

  const openEditVersion = (record: any) => {
    setEditingVersion(record);
    versionForm.resetFields();
    versionForm.setFieldsValue({
      version_no: record.version_no,
      valid_from: record.valid_from ? dayjs(record.valid_from) : undefined,
      valid_to: record.valid_to ? dayjs(record.valid_to) : undefined,
      pricing_mode: record.pricing_mode,
      note: record.note,
      is_active: record.is_active,
    });
    setVersionModal(true);
  };

  const submitVersion = async () => {
    const values = await versionForm.validateFields();
    const payload = {
      ...values,
      valid_from: values.valid_from ? dayjs(values.valid_from).format('YYYY-MM-DD') : undefined,
      valid_to: values.valid_to ? dayjs(values.valid_to).format('YYYY-MM-DD') : null,
    };
    try {
      if (editingVersion) {
        await pricingApi.updateVersion(editingVersion.id, payload);
        message.success('版本已更新');
      } else {
        await pricingApi.createVersion(currentList.id, payload);
        message.success('版本已创建');
      }
      setVersionModal(false);
      loadVersions(currentList.id);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeVersion = async (record: any) => {
    try {
      await pricingApi.deleteVersion(record.id);
      message.success('版本已删除');
      loadVersions(currentList.id);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  // ----- 价格 -----
  const openPrices = async (record: any) => {
    setCurrentVersion(record);
    setPriceDrawer(true);
    await loadPrices(record.id);
  };

  const loadPrices = async (versionId: number) => {
    setPriceLoading(true);
    try {
      const res = await pricingApi.prices({ version_id: versionId, page_size: 200 });
      setPrices(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载价格失败');
    } finally {
      setPriceLoading(false);
    }
  };

  const openCreatePrice = () => {
    setEditingPrice(null);
    priceForm.resetFields();
    priceForm.setFieldsValue({ min_qty: 0, is_active: true });
    setPriceModal(true);
  };

  const openEditPrice = (record: any) => {
    setEditingPrice(record);
    priceForm.resetFields();
    priceForm.setFieldsValue({
      sku: record.sku,
      partner: record.partner,
      uom: record.uom,
      min_qty: Number(record.min_qty || 0),
      price: Number(record.price),
      discount_schema: record.discount_schema,
      is_active: record.is_active,
    });
    setPriceModal(true);
  };

  const submitPrice = async () => {
    const values = await priceForm.validateFields();
    try {
      if (editingPrice) {
        await pricingApi.updatePrice(editingPrice.id, values);
        message.success('价格已更新');
      } else {
        await pricingApi.createPrice(currentVersion.id, values);
        message.success('价格已新增');
      }
      setPriceModal(false);
      loadPrices(currentVersion.id);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removePrice = async (record: any) => {
    try {
      await pricingApi.deletePrice(record.id);
      message.success('价格已删除');
      loadPrices(currentVersion.id);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>价目表</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            销售/采购价目表 · 版本有效期 · SKU/客户/起订量阶梯价 · 可挂默认折扣方案
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="pricing:list:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreateList}>新增价目表</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="搜索编码/名称"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 150 }}
          placeholder="价目表类型"
          value={filters.list_type}
          options={LIST_TYPE_OPTIONS}
          onChange={(v) => { const next = { ...filters, list_type: v }; setFilters(next); load(1, next); }}
        />
        <Select
          allowClear
          style={{ width: 120 }}
          placeholder="状态"
          value={filters.is_active}
          options={[{ label: '启用', value: '1' }, { label: '停用', value: '0' }]}
          onChange={(v) => { const next = { ...filters, is_active: v }; setFilters(next); load(1, next); }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '编码', dataIndex: 'code', width: 130 },
          { title: '名称', dataIndex: 'name' },
          {
            title: '类型', dataIndex: 'list_type', width: 120,
            render: (v: string) => <Tag color={v === 'sales' ? 'blue' : 'orange'}>{v === 'sales' ? '销售' : '采购'}</Tag>,
          },
          { title: '币种', dataIndex: 'currency_code', width: 80 },
          { title: '默认折扣', dataIndex: 'discount_schema_name', width: 140, render: (v: string) => v || '-' },
          { title: '优先级', dataIndex: 'priority', width: 80 },
          {
            title: '状态', dataIndex: 'is_active', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
          },
          {
            title: '操作', key: 'action', width: 260,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<TagsOutlined />} onClick={() => openVersions(record)}>
                  版本/价格
                </Button>
                <Permission required="pricing:list:update">
                  <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEditList(record)}>编辑</Button>
                </Permission>
                <Permission required="pricing:list:delete">
                  <Popconfirm title="确认删除该价目表？" onConfirm={() => removeList(record)}>
                    <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editingList ? '编辑价目表' : '新增价目表'}
        open={listModal}
        onCancel={() => setListModal(false)}
        onOk={submitList}
        width={640}
        destroyOnClose
      >
        <Form form={listForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true, message: '请填写编码' }]}>
            <Input placeholder="如 SALES-2026" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请填写名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="list_type" label="类型" rules={[{ required: true }]}>
            <Select options={LIST_TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="currency" label="币种" rules={[{ required: true, message: '请选择币种' }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={currencies.map((c: any) => ({ label: `${c.code} ${c.name || ''}`, value: c.id }))}
            />
          </Form.Item>
          <Form.Item name="discount_schema" label="默认折扣方案">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={schemas.map((s: any) => ({ label: s.name, value: s.id }))}
            />
          </Form.Item>
          <Form.Item name="priority" label="取价优先级">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`版本 · ${currentList?.name || ''}`}
        open={versionDrawer}
        onClose={() => setVersionDrawer(false)}
        width={760}
        extra={(
          <Permission required="pricing:version:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreateVersion}>新建版本</Button>
          </Permission>
        )}
      >
        <Table
          rowKey="id"
          loading={versionLoading}
          dataSource={versions}
          size="small"
          pagination={false}
          columns={[
            { title: '版本号', dataIndex: 'version_no', width: 80, render: (v: number) => `v${v}` },
            { title: '生效日期', dataIndex: 'valid_from', width: 120 },
            { title: '失效日期', dataIndex: 'valid_to', width: 120, render: (v: string) => v || '-' },
            { title: '定价模式', dataIndex: 'pricing_mode_display', width: 150 },
            {
              title: '状态', dataIndex: 'is_active', width: 80,
              render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
            },
            {
              title: '操作', key: 'action', width: 200,
              render: (_: any, record: any) => (
                <Space size={0} wrap>
                  <Button type="link" size="small" onClick={() => openPrices(record)}>价格</Button>
                  <Permission required="pricing:version:update">
                    <Button type="link" size="small" onClick={() => openEditVersion(record)}>编辑</Button>
                  </Permission>
                  <Permission required="pricing:version:delete">
                    <Popconfirm title="确认删除该版本？" onConfirm={() => removeVersion(record)}>
                      <Button type="link" size="small" danger>删除</Button>
                    </Popconfirm>
                  </Permission>
                </Space>
              ),
            },
          ]}
        />
      </Drawer>

      <Modal
        title={editingVersion ? '编辑版本' : '新建版本'}
        open={versionModal}
        onCancel={() => setVersionModal(false)}
        onOk={submitVersion}
        destroyOnClose
      >
        <Form form={versionForm} layout="vertical">
          <Form.Item name="version_no" label="版本号" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="valid_from" label="生效日期" rules={[{ required: true, message: '请选择生效日期' }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="valid_to" label="失效日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="pricing_mode" label="定价模式">
            <Select options={PRICING_MODE_OPTIONS} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`价格 · ${currentList?.code || ''} v${currentVersion?.version_no || ''}`}
        open={priceDrawer}
        onClose={() => setPriceDrawer(false)}
        width={900}
        extra={(
          <Permission required="pricing:price:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreatePrice}>新增价格</Button>
          </Permission>
        )}
      >
        <Table
          rowKey="id"
          loading={priceLoading}
          dataSource={prices}
          size="small"
          pagination={{ pageSize: 20 }}
          columns={[
            { title: 'SKU', dataIndex: 'sku_code', width: 130 },
            { title: '商品', dataIndex: 'sku_name' },
            { title: '客户', dataIndex: 'partner_name', width: 130, render: (v: string) => v || '通用' },
            { title: '单位', dataIndex: 'uom_symbol', width: 80, render: (v: string) => v || '-' },
            { title: '起订量', dataIndex: 'min_qty', width: 100 },
            { title: '单价', dataIndex: 'price', width: 120, render: (v: any) => money(v) },
            { title: '折扣方案', dataIndex: 'discount_schema_name', width: 130, render: (v: string) => v || '-' },
            {
              title: '状态', dataIndex: 'is_active', width: 80,
              render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
            },
            {
              title: '操作', key: 'action', width: 140,
              render: (_: any, record: any) => (
                <Space size={0}>
                  <Permission required="pricing:price:update">
                    <Button type="link" size="small" onClick={() => openEditPrice(record)}>编辑</Button>
                  </Permission>
                  <Permission required="pricing:price:delete">
                    <Popconfirm title="确认删除该价格？" onConfirm={() => removePrice(record)}>
                      <Button type="link" size="small" danger>删除</Button>
                    </Popconfirm>
                  </Permission>
                </Space>
              ),
            },
          ]}
        />
      </Drawer>

      <Modal
        title={editingPrice ? '编辑价格' : '新增价格'}
        open={priceModal}
        onCancel={() => setPriceModal(false)}
        onOk={submitPrice}
        width={640}
        destroyOnClose
      >
        <Form form={priceForm} layout="vertical">
          <Form.Item name="sku" label="SKU" rules={[{ required: true, message: '请选择 SKU' }]}>
            <SkuSelect />
          </Form.Item>
          <Form.Item name="partner" label="指定客户（留空=通用价）">
            <PartnerSelect type="customer" />
          </Form.Item>
          <Form.Item name="uom" label="计价单位（留空=基本单位）">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={uoms.map((u: any) => ({ label: `${u.name}（${u.symbol || ''}）`, value: u.id }))}
            />
          </Form.Item>
          <Form.Item name="min_qty" label="起订数量">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="price" label="单价" rules={[{ required: true, message: '请填写单价' }]}>
            <InputNumber min={0} precision={6} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="discount_schema" label="折扣方案（留空=价目表默认）">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={schemas.map((s: any) => ({ label: s.name, value: s.id }))}
            />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default PriceListManagement;