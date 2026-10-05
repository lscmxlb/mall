import React, { useState, useEffect, useRef } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  Popconfirm, Drawer, Descriptions, Tree,
} from 'antd';
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined, EyeOutlined,
  CheckCircleOutlined, ApartmentOutlined,
} from '@ant-design/icons';
import { bomApi, productApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  active: { label: '启用', color: 'success' },
  archived: { label: '归档', color: 'warning' },
};

const statusTag = (status: string, display?: string) => {
  const meta = STATUS_META[status] || { label: status, color: 'default' };
  return <Tag color={meta.color}>{display || meta.label}</Tag>;
};

interface SkuOption { label: string; value: number; sku: any }

const SkuSelect: React.FC<{
  value?: number;
  onChange?: (v: number, opt: SkuOption) => void;
  seedOptions?: { label: string; options: SkuOption[] }[];
  placeholder?: string;
}> = ({ value, onChange, seedOptions = [], placeholder = '搜索商品/SKU' }) => {
  const [groups, setGroups] = useState<{ label: string; options: SkuOption[] }[]>(seedOptions);
  const [fetching, setFetching] = useState(false);
  const timer = useRef<any>();

  useEffect(() => { setGroups(seedOptions); }, [seedOptions]);

  const doSearch = async (kw: string) => {
    setFetching(true);
    try {
      const res = await productApi.list({ q: kw, page_size: 20 });
      const list = (res.data?.results || []).map((p: any) => ({
        label: p.title,
        options: (p.skus || [])
          .filter((s: any) => s.is_active)
          .map((s: any) => ({
            label: `${s.spec_display || s.code}`,
            value: s.id,
            sku: s,
          })),
      })).filter((g: any) => g.options.length);
      setGroups(list.length ? list : seedOptions);
    } catch {
      setGroups(seedOptions);
    }
    setFetching(false);
  };

  const handleSearch = (kw: string) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => doSearch(kw), 300);
  };

  return (
    <Select
      showSearch
      allowClear
      placeholder={placeholder}
      value={value}
      options={groups}
      loading={fetching}
      filterOption={false}
      onSearch={handleSearch}
      onFocus={() => { if (groups.length === 0) doSearch(''); }}
      onChange={(v, opt: any) => onChange?.(v, opt)}
      style={{ width: '100%' }}
    />
  );
};

const toTreeData = (node: any, path: string): any => ({
  key: `${path}-${node.sku_id}`,
  title: (
    <span>
      {node.product_title} / {node.sku_code}
      <span style={{ color: '#1677ff', marginLeft: 8 }}>× {node.quantity}</span>
      <Tag style={{ marginLeft: 8 }} color={node.has_bom ? 'blue' : 'default'}>
        {node.has_bom ? `BOM ${node.bom_code}` : '外购'}
      </Tag>
    </span>
  ),
  children: (node.children || []).map((c: any, i: number) => toTreeData(c, `${path}-${i}`)),
});

const BomManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ status?: string; q?: string }>({});

  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const [skuSeed, setSkuSeed] = useState<{ label: string; options: SkuOption[] }[]>([]);
  const [formLoading, setFormLoading] = useState(false);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [reqQty, setReqQty] = useState<number>(1);
  const [reqData, setReqData] = useState<any>(null);
  const [reqLoading, setReqLoading] = useState(false);

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.status) params.status = f.status;
      if (f.q) params.q = f.q;
      const res = await bomApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(1); }, []);

  const loadSkuSeed = async () => {
    try {
      const res = await productApi.list({ q: '', page_size: 20 });
      const list = (res.data?.results || []).map((p: any) => ({
        label: p.title,
        options: (p.skus || []).filter((s: any) => s.is_active).map((s: any) => ({
          label: `${s.spec_display || s.code}`,
          value: s.id,
          sku: s,
        })),
      })).filter((g: any) => g.options.length);
      setSkuSeed(list);
    } catch { /* 忽略 */ }
  };

  const openCreate = async () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ items: [{ quantity: 1, loss_rate: 0 }] });
    await loadSkuSeed();
    setModalVisible(true);
  };

  const openEdit = async (record: any) => {
    setEditing(record);
    setFormLoading(true);
    try {
      const res = await bomApi.detail(record.id);
      const bom = res.data;
      form.resetFields();
      form.setFieldsValue({
        remark: bom.remark,
        items: (bom.items || []).map((it: any) => ({
          sku_id: it.sku, quantity: Number(it.quantity), loss_rate: Number(it.loss_rate),
        })),
      });
    } catch (e: any) {
      message.error(e?.message || '加载明细失败');
    }
    await loadSkuSeed();
    setFormLoading(false);
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const items = (values.items || []).map((it: any) => ({
      sku_id: it.sku_id, quantity: it.quantity, loss_rate: it.loss_rate || 0,
    }));
    if (!items.length) {
      message.warning('至少添加一条子件明细');
      return;
    }
    const payload: Record<string, any> = { remark: values.remark || '', items };
    if (!editing) payload.sku_id = values.sku_id;
    try {
      if (editing) {
        await bomApi.update(editing.id, payload);
        message.success('BOM 已更新');
      } else {
        await bomApi.create(payload);
        message.success('BOM 已创建（草稿）');
      }
      setModalVisible(false);
      fetchData(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const handleActivate = async (record: any) => {
    try {
      await bomApi.activate(record.id);
      message.success(`BOM v${record.version} 已启用（同 SKU 旧版本自动归档）`);
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '启用失败');
    }
  };

  const handleDelete = async (record: any) => {
    try {
      await bomApi.delete(record.id);
      message.success('已删除');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const loadRequirements = async (skuId: number, quantity: number) => {
    if (!skuId || !quantity || quantity <= 0) {
      message.warning('请输入大于 0 的展开数量');
      return;
    }
    setReqLoading(true);
    try {
      const res = await bomApi.requirements({ sku_id: skuId, quantity });
      setReqData(res.data);
    } catch (e: any) {
      message.error(e?.message || '需求展开失败');
      setReqData(null);
    }
    setReqLoading(false);
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    setDetailLoading(true);
    setReqData(null);
    setReqQty(1);
    try {
      const res = await bomApi.detail(record.id);
      setDetail(res.data);
      loadRequirements(res.data.sku, 1);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
    setDetailLoading(false);
  };

  const columns = [
    { title: 'BOM 编号', dataIndex: 'code', key: 'code', width: 170 },
    { title: '目标商品', dataIndex: 'product_title', key: 'product_title' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '版本', dataIndex: 'version', key: 'version', width: 80, render: (v: number) => `v${v}` },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string, r: any) => statusTag(v, r.status_display) },
    { title: '子件数', dataIndex: 'item_count', key: 'item_count', width: 80 },
    { title: '创建人', dataIndex: 'created_by_name', key: 'created_by_name', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 300,
      render: (_: any, record: any) => (
        <Space size="small" wrap>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.status === 'draft' && (
            <Permission required="production:bom:update">
              <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
            </Permission>
          )}
          {record.status === 'draft' && (
            <Permission required="production:bom:activate">
              <Popconfirm title={`启用 BOM v${record.version}？同 SKU 旧启用版本将自动归档`} onConfirm={() => handleActivate(record)}>
                <Button type="link" size="small" icon={<CheckCircleOutlined />}>启用</Button>
              </Popconfirm>
            </Permission>
          )}
          {record.status === 'draft' && (
            <Permission required="production:bom:delete">
              <Popconfirm title={`删除「${record.code}」？`} onConfirm={() => handleDelete(record)}>
                <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>BOM 管理</h2>
        <Permission required="production:bom:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增 BOM</Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 140 }}
          placeholder="状态"
          allowClear
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
        >
          {Object.entries(STATUS_META).map(([k, m]) => <Option key={k} value={k}>{m.label}</Option>)}
        </Select>
        <Input
          style={{ width: 240 }}
          placeholder="BOM 编号 / SKU 编码 / 商品名称"
          value={filters.q}
          onChange={(e) => setFilters({ ...filters, q: e.target.value })}
          onPressEnter={() => fetchData(1)}
        />
        <Button type="primary" onClick={() => fetchData(1)}>查询</Button>
        <Button icon={<ReloadOutlined />} onClick={() => { setFilters({}); fetchData(1, {}); }}>重置</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Modal
        title={editing ? `编辑 BOM ${editing.code}（v${editing.version}）` : '新增 BOM'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={820}
        destroyOnClose
        confirmLoading={formLoading}
      >
        <Form form={form} layout="vertical">
          {editing ? (
            <Form.Item label="目标 SKU">
              <Input value={`${editing.product_title} / ${editing.sku_code}`} disabled />
            </Form.Item>
          ) : (
            <Form.Item name="sku_id" label="目标 SKU（生产该 SKU 时套用本 BOM）" rules={[{ required: true, message: '请选择目标 SKU' }]}>
              <SkuSelect seedOptions={skuSeed} />
            </Form.Item>
          )}
          <Form.Item name="remark" label="备注">
            <Input maxLength={300} />
          </Form.Item>

          <div style={{ fontWeight: 500, marginBottom: 8 }}>子件明细（用量为单件消耗，损耗率 %）</div>
          <Form.List name="items">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...rest }) => (
                  <Space key={key} style={{ display: 'flex', marginBottom: 8 }} align="baseline">
                    <Form.Item {...rest} name={[name, 'sku_id']} rules={[{ required: true, message: '请选择子件 SKU' }]} style={{ width: 340 }}>
                      <SkuSelect seedOptions={skuSeed} placeholder="搜索子件 SKU" />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'quantity']} rules={[{ required: true, message: '单位用量' }]}>
                      <InputNumber min={0.0001} precision={4} placeholder="单位用量" style={{ width: 120 }} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'loss_rate']}>
                      <InputNumber min={0} max={100} precision={2} placeholder="损耗率%" style={{ width: 110 }} />
                    </Form.Item>
                    <Button type="link" danger onClick={() => remove(name)}>删除</Button>
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ quantity: 1, loss_rate: 0 })} icon={<PlusOutlined />} style={{ width: 200 }}>
                  添加子件
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `BOM ${detail.code}（v${detail.version}）` : 'BOM 详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={820}
        loading={detailLoading}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="编号">{detail.code}</Descriptions.Item>
              <Descriptions.Item label="状态">{statusTag(detail.status, detail.status_display)}</Descriptions.Item>
              <Descriptions.Item label="目标商品">{detail.product_title}</Descriptions.Item>
              <Descriptions.Item label="SKU">{detail.sku_code}</Descriptions.Item>
              <Descriptions.Item label="版本">v{detail.version}</Descriptions.Item>
              <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="启用时间">{detail.activated_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注">{detail.remark || '-'}</Descriptions.Item>
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>子件明细</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.items || []}
              columns={[
                { title: '商品', dataIndex: 'product_title', key: 'product_title' },
                { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
                { title: '单位用量', dataIndex: 'quantity', key: 'quantity' },
                { title: '损耗率%', dataIndex: 'loss_rate', key: 'loss_rate' },
                { title: '含损耗单耗', dataIndex: 'effective_quantity', key: 'effective_quantity' },
              ]}
            />

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>
              <ApartmentOutlined /> 需求展开（多层，仅启用 BOM 参与）
            </div>
            <Space style={{ marginBottom: 12 }}>
              <span style={{ color: '#666' }}>展开数量</span>
              <InputNumber min={1} value={reqQty} onChange={(v) => setReqQty(v || 1)} style={{ width: 120 }} />
              <Button loading={reqLoading} onClick={() => loadRequirements(detail.sku, reqQty)}>展开</Button>
            </Space>
            {reqData && (
              <>
                <Tree
                  defaultExpandAll
                  selectable={false}
                  treeData={[toTreeData(reqData.tree, 'root')]}
                  style={{ background: '#fafafa', padding: 12, borderRadius: 6 }}
                />
                <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>外购件汇总（叶子）</div>
                <Table
                  size="small"
                  rowKey="sku_id"
                  pagination={false}
                  dataSource={reqData.leaves || []}
                  columns={[
                    { title: '商品', dataIndex: 'product_title', key: 'product_title' },
                    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
                    { title: '需求量', dataIndex: 'quantity', key: 'quantity' },
                  ]}
                />
              </>
            )}
          </>
        )}
      </Drawer>
    </div>
  );
};

export default BomManagement;
