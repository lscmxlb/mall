import React, { useState, useEffect, useRef } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Tag, Select, Space,
  Popconfirm, Drawer, Descriptions, Timeline, Alert, DatePicker, Tabs,
} from 'antd';
import {
  PlusOutlined, EditOutlined, DeleteOutlined, ReloadOutlined, EyeOutlined,
  CheckOutlined, InboxOutlined, ExportOutlined, StopOutlined, DollarOutlined,
  ApartmentOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { productionOrderApi, productionPostingApi, warehouseApi, productApi } from '../../services/api';
import Permission from '../../components/auth/Permission';
import { hasPermissionKey } from '../../utils/permissions';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  confirmed: { label: '已确认', color: 'processing' },
  in_progress: { label: '生产中', color: 'warning' },
  completed: { label: '已完工', color: 'success' },
  cancelled: { label: '已取消', color: 'error' },
};

const statusTag = (status: string, display?: string) => {
  const meta = STATUS_META[status] || { label: status, color: 'default' };
  return <Tag color={meta.color}>{display || meta.label}</Tag>;
};

const COST_TYPE_OPTIONS = [
  { value: 'labor', label: '人工费用' },
  { value: 'manufacturing', label: '制造费用' },
  { value: 'other', label: '其他' },
];

interface SkuOption { label: string; value: number; sku: any }

const SkuSelect: React.FC<{
  value?: number;
  onChange?: (v: number, opt: SkuOption) => void;
  seedOptions?: { label: string; options: SkuOption[] }[];
}> = ({ value, onChange, seedOptions = [] }) => {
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
      placeholder="搜索商品/SKU"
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

const ProductionOrderManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ status?: string; parent_only?: string; q?: string }>({});
  const [warehouses, setWarehouses] = useState<any[]>([]);

  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const [skuSeed, setSkuSeed] = useState<{ label: string; options: SkuOption[] }[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [logs, setLogs] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState('detail');

  const [costs, setCosts] = useState<any>(null);
  const [costsLoading, setCostsLoading] = useState(false);
  const [costForm] = Form.useForm();

  const [issueVisible, setIssueVisible] = useState(false);
  const [issueRows, setIssueRows] = useState<any[]>([]);
  const [issueOrder, setIssueOrder] = useState<any>(null);

  const [produceVisible, setProduceVisible] = useState(false);
  const [produceOrder, setProduceOrder] = useState<any>(null);
  const [produceForm] = Form.useForm();

  const [cancelVisible, setCancelVisible] = useState(false);
  const [cancelTarget, setCancelTarget] = useState<any>(null);
  const [cancelReason, setCancelReason] = useState('');

  const canViewCost = hasPermissionKey('production:cost:view');

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.status) params.status = f.status;
      if (f.parent_only) params.parent_only = f.parent_only;
      if (f.q) params.q = f.q;
      const res = await productionOrderApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  const fetchOptions = async () => {
    try {
      const wRes = await warehouseApi.list();
      setWarehouses(wRes.data?.results || wRes.data || []);
    } catch { /* 忽略 */ }
  };

  useEffect(() => { fetchData(1); fetchOptions(); }, []);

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
    form.setFieldsValue({ quantity: 1, order_date: dayjs() });
    await loadSkuSeed();
    setModalVisible(true);
  };

  const openEdit = async (record: any) => {
    setEditing(record);
    const res = await productionOrderApi.detail(record.id);
    const order = res.data;
    form.resetFields();
    form.setFieldsValue({
      quantity: order.quantity,
      warehouse_id: order.warehouse || undefined,
      order_date: order.order_date ? dayjs(order.order_date) : undefined,
      expected_date: order.expected_date ? dayjs(order.expected_date) : undefined,
      note: order.note,
    });
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const payload: Record<string, any> = {
      quantity: values.quantity,
      warehouse_id: values.warehouse_id || undefined,
      order_date: values.order_date ? values.order_date.format('YYYY-MM-DD') : undefined,
      expected_date: values.expected_date ? values.expected_date.format('YYYY-MM-DD') : null,
      note: values.note || '',
    };
    if (!editing) payload.sku_id = values.sku_id;
    try {
      if (editing) {
        await productionOrderApi.update(editing.id, payload);
        message.success('生产单已更新');
      } else {
        await productionOrderApi.create(payload);
        message.success('生产单已创建（草稿，BOM 缺省取启用版本）');
      }
      setModalVisible(false);
      fetchData(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const handleConfirm = async (record: any) => {
    try {
      const res = await productionOrderApi.confirm(record.id);
      if (res.status === 202 && res.data?.approval_required) {
        message.info(`已提交审批：${res.data.approval?.flow_name || ''}，等待审批处理`);
      } else {
        message.success('生产单已确认（已生成领料行，半成品自动建子单）');
      }
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '确认失败');
    }
  };

  const handleDelete = async (record: any) => {
    try {
      await productionOrderApi.delete(record.id);
      message.success('已删除');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    setDetailLoading(true);
    setActiveTab('detail');
    setCosts(null);
    try {
      const res = await productionOrderApi.detail(record.id);
      setDetail(res.data);
      const logsRes = await productionOrderApi.logs(record.id);
      setLogs(logsRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
    setDetailLoading(false);
  };

  const loadCosts = async (orderId: number) => {
    setCostsLoading(true);
    try {
      const res = await productionOrderApi.costs(orderId);
      setCosts(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载成本失败');
      setCosts(null);
    }
    setCostsLoading(false);
  };

  const handleTabChange = (key: string) => {
    setActiveTab(key);
    if (key === 'costs' && detail) loadCosts(detail.id);
  };

  const refreshDetail = (orderId: number) => {
    if (detailVisible && detail?.id === orderId) {
      openDetail({ id: orderId });
    }
  };

  const openIssue = async (record: any) => {
    try {
      const res = await productionOrderApi.detail(record.id);
      const order = res.data;
      const rows = (order.lines || []).map((l: any) => ({
        line_id: l.id,
        product_title: l.product_title,
        sku_code: l.sku_code,
        required: l.required_quantity,
        issued: l.issued_quantity,
        outstanding: l.outstanding_quantity,
        quantity: 0,
      }));
      if (!rows.some((r: any) => r.outstanding > 0)) {
        message.info('本单已无待领料明细');
        return;
      }
      setIssueOrder(order);
      setIssueRows(rows);
      setIssueVisible(true);
    } catch (e: any) {
      message.error(e?.message || '加载明细失败');
    }
  };

  const handleIssue = async () => {
    const items = issueRows
      .filter((r) => r.quantity > 0)
      .map((r) => ({ line_id: r.line_id, quantity: r.quantity }));
    if (!items.length) {
      message.warning('请填写领料数量');
      return;
    }
    try {
      await productionOrderApi.issue(issueOrder.id, items);
      message.success('领料已出库（produce_issue 流水）');
      setIssueVisible(false);
      fetchData(page);
      refreshDetail(issueOrder.id);
    } catch (e: any) {
      message.error(e?.message || '领料失败');
    }
  };

  const openProduce = async (record: any) => {
    try {
      const res = await productionOrderApi.detail(record.id);
      const order = res.data;
      setProduceOrder(order);
      produceForm.resetFields();
      produceForm.setFieldsValue({ quantity: order.remaining_quantity, waste_quantity: 0 });
      setProduceVisible(true);
    } catch (e: any) {
      message.error(e?.message || '加载生产单失败');
    }
  };

  const handleProduce = async () => {
    const values = await produceForm.validateFields();
    const quantity = values.quantity || 0;
    const waste = values.waste_quantity || 0;
    if (!quantity && !waste) {
      message.warning('合格品与废品数量不能同时为 0');
      return;
    }
    try {
      const res = await productionOrderApi.produce(produceOrder.id, {
        quantity, waste_quantity: waste, remark: values.remark || '',
      });
      if (res.data?.status === 'completed') {
        message.success('产出已入库，产量达标自动结单（成本已结算）');
      } else {
        message.success('产出已入库（produce_in 流水），废品已登记');
      }
      setProduceVisible(false);
      fetchData(page);
      refreshDetail(produceOrder.id);
    } catch (e: any) {
      message.error(e?.message || '产出失败');
    }
  };

  const handleCancel = async () => {
    try {
      await productionOrderApi.cancel(cancelTarget.id, cancelReason);
      message.success('生产单已取消');
      setCancelVisible(false);
      setCancelReason('');
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '取消失败');
    }
  };

  const handleCostAdd = async () => {
    const values = await costForm.validateFields();
    try {
      await productionOrderApi.costAdd(detail.id, {
        cost_type: values.cost_type,
        amount: values.amount,
        remark: values.remark || '',
      });
      message.success('费用行已录入');
      costForm.resetFields();
      loadCosts(detail.id);
    } catch (e: any) {
      message.error(e?.message || '录入失败');
    }
  };

  const handleCostDelete = async (costId: number) => {
    try {
      await productionOrderApi.costDelete(detail.id, costId);
      message.success('费用行已删除');
      loadCosts(detail.id);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const handlePostOrder = async () => {
    try {
      await productionPostingApi.post(detail.id);
      message.success('生产完工已过账（材料/工费结转，产出入库）');
      refreshDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '过账失败');
    }
  };

  const columns = [
    {
      title: '单号', dataIndex: 'code', key: 'code', width: 190,
      render: (v: string, r: any) => (
        <Space size={4}>
          {v}
          {r.parent_order && <Tag color="purple">子单</Tag>}
        </Space>
      ),
    },
    { title: '产出商品', dataIndex: 'product_title', key: 'product_title' },
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '计划', dataIndex: 'quantity', key: 'quantity', width: 70 },
    { title: '已产', dataIndex: 'produced_quantity', key: 'produced_quantity', width: 70 },
    { title: '废品', dataIndex: 'waste_quantity', key: 'waste_quantity', width: 70 },
    { title: '状态', dataIndex: 'status', key: 'status', render: (v: string, r: any) => statusTag(v, r.status_display) },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name', render: (v: string) => v || '-' },
    { title: '预计完工', dataIndex: 'expected_date', key: 'expected_date', render: (v: string) => v || '-' },
    { title: '创建人', dataIndex: 'created_by_name', key: 'created_by_name', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 330,
      render: (_: any, record: any) => (
        <Space size="small" wrap>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
          {record.status === 'draft' && (
            <Permission required="production:order:update">
              <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
            </Permission>
          )}
          {record.status === 'draft' && (
            <Permission required="production:order:confirm">
              <Popconfirm title="确认该生产单？将按 BOM 生成领料行（命中审批策略则转待审批）" onConfirm={() => handleConfirm(record)}>
                <Button type="link" size="small" icon={<CheckOutlined />}>确认</Button>
              </Popconfirm>
            </Permission>
          )}
          {(record.status === 'confirmed' || record.status === 'in_progress') && (
            <Permission required="production:order:issue">
              <Button type="link" size="small" icon={<InboxOutlined />} onClick={() => openIssue(record)}>领料</Button>
            </Permission>
          )}
          {(record.status === 'confirmed' || record.status === 'in_progress') && (
            <Permission required="production:order:produce">
              <Button type="link" size="small" icon={<ExportOutlined />} onClick={() => openProduce(record)}>产出</Button>
            </Permission>
          )}
          {(record.status === 'draft' || record.status === 'confirmed') && (
            <Permission required="production:order:cancel">
              <Button type="link" size="small" icon={<StopOutlined />} onClick={() => { setCancelTarget(record); setCancelReason(''); setCancelVisible(true); }}>取消</Button>
            </Permission>
          )}
          {record.status === 'draft' && (
            <Permission required="production:order:delete">
              <Popconfirm title={`删除「${record.code}」？`} onConfirm={() => handleDelete(record)}>
                <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  const detailTab = detail && (
    <>
      {detail.pending_approval && (
        <Alert
          style={{ marginBottom: 16 }}
          type="warning"
          showIcon
          message={`待审批：${detail.pending_approval.flow_name}（当前节点：${detail.pending_approval.current_node_name || '-'}）`}
        />
      )}
      <Descriptions column={2} bordered size="small">
        <Descriptions.Item label="单号">{detail.code}</Descriptions.Item>
        <Descriptions.Item label="状态">{statusTag(detail.status, detail.status_display)}</Descriptions.Item>
        <Descriptions.Item label="产出商品">{detail.product_title}</Descriptions.Item>
        <Descriptions.Item label="SKU">{detail.sku_code}</Descriptions.Item>
        <Descriptions.Item label="计划产量">{detail.quantity}</Descriptions.Item>
        <Descriptions.Item label="已产 / 废品">
          {detail.produced_quantity} / {detail.waste_quantity}（剩余 {detail.remaining_quantity}）
        </Descriptions.Item>
        <Descriptions.Item label="BOM">{detail.bom_code || '-'}</Descriptions.Item>
        <Descriptions.Item label="仓库">{detail.warehouse_name || '-'}</Descriptions.Item>
        <Descriptions.Item label="父单">{detail.parent_order_code || '-'}</Descriptions.Item>
        <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
        <Descriptions.Item label="下单日期">{detail.order_date || '-'}</Descriptions.Item>
        <Descriptions.Item label="预计完工">{detail.expected_date || '-'}</Descriptions.Item>
        <Descriptions.Item label="确认时间">{detail.confirmed_at ? dayjs(detail.confirmed_at).format('YYYY-MM-DD HH:mm') : '-'}</Descriptions.Item>
        <Descriptions.Item label="完工时间">{detail.completed_at ? dayjs(detail.completed_at).format('YYYY-MM-DD HH:mm') : '-'}</Descriptions.Item>
        <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
      </Descriptions>

      {detail.status === 'completed' && (
        <Alert
          style={{ marginTop: 12 }}
          type={detail.posted === 'Y' ? 'success' : detail.posted === 'E' ? 'error' : 'warning'}
          showIcon
          message={
            detail.posted === 'Y'
              ? '已过账：材料/工费转入生产成本，产出入库已记账'
              : detail.posted === 'E'
                ? `过账失败：${detail.posting_note || '会计科目未配置，请检查后重试'}`
                : '未过账：可手动执行生产完工结转'
          }
          action={(
            <Permission required="production:order:post">
              <Button size="small" onClick={handlePostOrder} disabled={detail.posted === 'Y'}>
                {detail.posted === 'E' ? '重试过账' : '过账'}
              </Button>
            </Permission>
          )}
        />
      )}

      <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>领料明细（BOM 快照）</div>
      <Table
        size="small"
        rowKey="id"
        pagination={false}
        dataSource={detail.lines || []}
        columns={[
          { title: '物料', dataIndex: 'product_title', key: 'product_title' },
          { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
          { title: '应领', dataIndex: 'required_quantity', key: 'required_quantity' },
          { title: '已领', dataIndex: 'issued_quantity', key: 'issued_quantity' },
          { title: '未领', dataIndex: 'outstanding_quantity', key: 'outstanding_quantity' },
        ]}
      />

      {(detail.sub_orders || []).length > 0 && (
        <>
          <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>
            <ApartmentOutlined /> 半成品子单（分层展开）
          </div>
          <Table
            size="small"
            rowKey="id"
            pagination={false}
            dataSource={detail.sub_orders || []}
            columns={[
              { title: '子单号', dataIndex: 'code', key: 'code' },
              { title: '半成品 SKU', dataIndex: 'sku_code', key: 'sku_code' },
              { title: '数量', dataIndex: 'quantity', key: 'quantity' },
              { title: '状态', dataIndex: 'status', key: 'status', render: (v: string, r: any) => statusTag(v, r.status_display) },
              {
                title: '操作', key: 'action',
                render: (_: any, r: any) => (
                  <Button type="link" size="small" onClick={() => openDetail({ id: r.id })}>查看子单</Button>
                ),
              },
            ]}
          />
        </>
      )}

      {!detail.parent_order && (
        <>
          <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>操作日志</div>
          {logs.length ? (
            <Timeline
              items={logs.map((l: any) => ({
                children: (
                  <div>
                    <div style={{ fontWeight: 500 }}>{l.description}</div>
                    <div style={{ color: '#999', fontSize: 12 }}>
                      {l.username || '-'} · {dayjs(l.created_at).format('YYYY-MM-DD HH:mm')}
                    </div>
                  </div>
                ),
              }))}
            />
          ) : <div style={{ color: '#999' }}>暂无日志</div>}
        </>
      )}
    </>
  );

  const costsTab = (
    <>
      {costs && (
        <>
          <Descriptions column={3} bordered size="small">
            <Descriptions.Item label="材料成本">¥{costs.material_cost}</Descriptions.Item>
            <Descriptions.Item label="工费">¥{costs.labor_cost}</Descriptions.Item>
            <Descriptions.Item label="总成本">¥{costs.total_cost}</Descriptions.Item>
            <Descriptions.Item label="合格产出">{costs.produced_quantity}</Descriptions.Item>
            <Descriptions.Item label="单位成本">{costs.unit_cost !== null ? `¥${costs.unit_cost}` : '-'}</Descriptions.Item>
            <Descriptions.Item label="完工尾差">
              {'rounding_diff' in costs ? `¥${costs.rounding_diff}` : '-'}
            </Descriptions.Item>
          </Descriptions>
          {(detail?.status === 'completed' || detail?.status === 'cancelled') && (
            <Alert style={{ marginTop: 12 }} type="info" showIcon message="已完工/已取消，成本已封账（不可增删费用行）" />
          )}

          <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>材料成本明细（按领料流水快照）</div>
          <Table
            size="small"
            rowKey="sku_id"
            pagination={false}
            dataSource={costs.materials || []}
            columns={[
              { title: '物料', dataIndex: 'product_title', key: 'product_title' },
              { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
              { title: '已领数量', dataIndex: 'issued_quantity', key: 'issued_quantity' },
              { title: '均价', dataIndex: 'unit_cost', key: 'unit_cost', render: (v: any) => (v !== null ? `¥${v}` : '-') },
              { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
              { title: '待定价数量', dataIndex: 'unpriced_quantity', key: 'unpriced_quantity' },
            ]}
          />

          <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>费用行（人工/制造费用）</div>
          <Table
            size="small"
            rowKey="id"
            pagination={false}
            dataSource={costs.cost_lines || []}
            columns={[
              { title: '类型', dataIndex: 'cost_type_display', key: 'cost_type_display' },
              { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
              { title: '备注', dataIndex: 'remark', key: 'remark', render: (v: string) => v || '-' },
              { title: '录入人', dataIndex: 'username', key: 'username' },
              {
                title: '录入时间', dataIndex: 'created_at', key: 'created_at',
                render: (v: string) => (v ? dayjs(v).format('YYYY-MM-DD HH:mm') : '-'),
              },
              {
                title: '操作', key: 'action',
                render: (_: any, r: any) => (
                  <Permission required="production:cost:delete">
                    <Popconfirm title="删除该费用行？" onConfirm={() => handleCostDelete(r.id)}>
                      <Button type="link" size="small" danger disabled={detail?.status === 'completed' || detail?.status === 'cancelled'}>删除</Button>
                    </Popconfirm>
                  </Permission>
                ),
              },
            ]}
          />

          {detail?.status !== 'completed' && detail?.status !== 'cancelled' && (
            <Permission required="production:cost:create">
              <Space style={{ marginTop: 12 }} align="baseline" wrap>
                <Form form={costForm} layout="inline" style={{ display: 'flex', gap: 8 }}>
                  <Form.Item name="cost_type" initialValue="labor" style={{ marginInlineEnd: 0 }}>
                    <Select style={{ width: 140 }}>
                      {COST_TYPE_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
                    </Select>
                  </Form.Item>
                  <Form.Item name="amount" rules={[{ required: true, message: '金额' }]} style={{ marginInlineEnd: 0 }}>
                    <InputNumber min={0.01} precision={2} placeholder="金额" style={{ width: 140 }} />
                  </Form.Item>
                  <Form.Item name="remark" style={{ marginInlineEnd: 0 }}>
                    <Input placeholder="备注" style={{ width: 200 }} />
                  </Form.Item>
                  <Form.Item style={{ marginInlineEnd: 0 }}>
                    <Button type="primary" icon={<DollarOutlined />} onClick={handleCostAdd}>录入费用</Button>
                  </Form.Item>
                </Form>
              </Space>
            </Permission>
          )}
        </>
      )}
      {!costs && costsLoading && <div style={{ color: '#999' }}>加载中…</div>}
    </>
  );

  const tabItems = [
    { key: 'detail', label: '明细', children: detailTab },
  ];
  if (canViewCost) tabItems.push({ key: 'costs', label: '成本', children: costsTab });

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>生产单</h2>
        <Permission required="production:order:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增生产单</Button>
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
        <Select
          style={{ width: 140 }}
          placeholder="范围"
          allowClear
          value={filters.parent_only}
          onChange={(v) => setFilters({ ...filters, parent_only: v })}
        >
          <Option value="1">仅主单</Option>
        </Select>
        <Input
          style={{ width: 240 }}
          placeholder="单号 / SKU 编码 / 商品名称"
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
        title={editing ? `编辑生产单 ${editing.code}` : '新增生产单'}
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={680}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          {editing ? (
            <Form.Item label="产出 SKU">
              <Input value={`${editing.product_title} / ${editing.sku_code}`} disabled />
            </Form.Item>
          ) : (
            <Form.Item name="sku_id" label="产出 SKU（缺省套用其启用 BOM）" rules={[{ required: true, message: '请选择产出 SKU' }]}>
              <SkuSelect seedOptions={skuSeed} />
            </Form.Item>
          )}
          <Space size="large" style={{ display: 'flex' }} wrap>
            <Form.Item name="quantity" label="计划产量" rules={[{ required: true, message: '请输入计划产量' }]}>
              <InputNumber min={1} style={{ width: 140 }} />
            </Form.Item>
            <Form.Item name="warehouse_id" label="入库/领料仓库">
              <Select style={{ width: 200 }} allowClear placeholder="缺省默认仓">
                {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
              </Select>
            </Form.Item>
          </Space>
          <Space size="large" style={{ display: 'flex' }} wrap>
            <Form.Item name="order_date" label="下单日期">
              <DatePicker />
            </Form.Item>
            <Form.Item name="expected_date" label="预计完工">
              <DatePicker />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `生产单 ${detail.code}` : '生产单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={880}
        loading={detailLoading}
      >
        {detail && (
          <Tabs activeKey={activeTab} onChange={handleTabChange} items={tabItems} destroyInactiveTabPane />
        )}
      </Drawer>

      <Modal
        title={`生产领料 ${issueOrder?.code || ''}`}
        open={issueVisible}
        onOk={handleIssue}
        onCancel={() => setIssueVisible(false)}
        okText="确认领料"
        width={680}
      >
        <div style={{ color: '#666', marginBottom: 12 }}>填写本次领料数量（不超过未领数量），领料后按流水快照计入成本。</div>
        <Table
          size="small"
          rowKey="line_id"
          pagination={false}
          dataSource={issueRows}
          columns={[
            { title: '物料', dataIndex: 'product_title', key: 'product_title' },
            { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
            { title: '应领', dataIndex: 'required', key: 'required' },
            { title: '已领', dataIndex: 'issued', key: 'issued' },
            { title: '未领', dataIndex: 'outstanding', key: 'outstanding' },
            {
              title: '本次领料', key: 'quantity',
              render: (_: any, r: any) => (
                <InputNumber
                  min={0}
                  max={r.outstanding}
                  value={r.quantity}
                  disabled={r.outstanding <= 0}
                  onChange={(v) => setIssueRows((rows) => rows.map((row) => row.line_id === r.line_id ? { ...row, quantity: v || 0 } : row))}
                />
              ),
            },
          ]}
        />
      </Modal>

      <Modal
        title={`产出登记 ${produceOrder?.code || ''}`}
        open={produceVisible}
        onOk={handleProduce}
        onCancel={() => setProduceVisible(false)}
        okText="确认产出"
        width={560}
      >
        <div style={{ color: '#666', marginBottom: 12 }}>
          合格品入库（produce_in 流水，按当前成本打运行快照）；废品仅登记不占计划。产量达标将自动结单并结算成本。
        </div>
        <Form form={produceForm} layout="vertical">
          <Space size="large" style={{ display: 'flex' }} wrap>
            <Form.Item name="quantity" label="合格品数量" rules={[{ required: true, message: '必填（可为 0）' }]}>
              <InputNumber min={0} max={produceOrder?.remaining_quantity} style={{ width: 150 }} />
            </Form.Item>
            <Form.Item name="waste_quantity" label="废品数量">
              <InputNumber min={0} style={{ width: 150 }} />
            </Form.Item>
          </Space>
          <Form.Item name="remark" label="备注">
            <Input maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`取消生产单 ${cancelTarget?.code || ''}`}
        open={cancelVisible}
        onOk={handleCancel}
        onCancel={() => setCancelVisible(false)}
        okText="确认取消"
        okButtonProps={{ danger: true }}
      >
        <Input.TextArea
          rows={3}
          placeholder="取消原因（可选）"
          value={cancelReason}
          onChange={(e) => setCancelReason(e.target.value)}
        />
      </Modal>
    </div>
  );
};

export default ProductionOrderManagement;
