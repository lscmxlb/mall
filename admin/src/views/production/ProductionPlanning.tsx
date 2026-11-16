import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, Select, Space, Tag, message,
  Popconfirm, Drawer, DatePicker, Tabs, Card, Row, Col, Statistic, Alert,
} from 'antd';
import {
  PlusOutlined, ReloadOutlined, PlayCircleOutlined, DeleteOutlined,
  ScheduleOutlined, CheckCircleOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  demandApi, forecastApi, resourceApi, mrpApi, warehouseApi, productApi,
  productionOrderApi,
} from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;
const { RangePicker } = DatePicker;

const STATUS_TAG: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  active: { label: '生效', color: 'success' },
  closed: { label: '已关闭', color: 'warning' },
  cancelled: { label: '已取消', color: 'default' },
};

const statusTag = (status: string, display?: string) => {
  const meta = STATUS_TAG[status] || { label: status, color: 'default' };
  return <Tag color={meta.color}>{display || meta.label}</Tag>;
};

interface SkuOption { label: string; value: number }

/** SKU 远程搜索（按商品聚合分组） */
const SkuPicker: React.FC<{
  value?: number;
  onChange?: (v: number) => void;
  placeholder?: string;
}> = ({ value, onChange, placeholder = '搜索商品/SKU' }) => {
  const [groups, setGroups] = useState<{ label: string; options: SkuOption[] }[]>([]);
  const [fetching, setFetching] = useState(false);
  const timer = useRef<any>();

  const doSearch = async (kw: string) => {
    setFetching(true);
    try {
      const res = await productApi.list({ q: kw, page_size: 20 });
      const list = (res.data?.results || []).map((p: any) => ({
        label: p.title,
        options: (p.skus || [])
          .filter((s: any) => s.is_active)
          .map((s: any) => ({ label: `${s.spec_display || s.code}`, value: s.id })),
      })).filter((g: any) => g.options.length);
      setGroups(list);
    } catch {
      setGroups([]);
    }
    setFetching(false);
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
      onSearch={(kw) => {
        clearTimeout(timer.current);
        timer.current = setTimeout(() => doSearch(kw), 300);
      }}
      onFocus={() => { if (!groups.length) doSearch(''); }}
      onChange={onChange}
      style={{ width: '100%' }}
    />
  );
};

const useWarehouses = () => {
  const [warehouses, setWarehouses] = useState<any[]>([]);
  useEffect(() => {
    warehouseApi.list().then((res) => {
      const list = res.data?.results || res.data || [];
      setWarehouses(Array.isArray(list) ? list : []);
    }).catch(() => setWarehouses([]));
  }, []);
  return warehouses;
};

const warehouseOptions = (warehouses: any[]) =>
  warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>);

// ------------------------------------------------------------------ 独立需求

const DemandTab: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<string | undefined>();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await demandApi.list({ status, page_size: 50 });
      setRows(res.data?.results || []);
    } catch (err: any) {
      message.error(err.message || '加载失败');
    }
    setLoading(false);
  }, [status]);

  useEffect(() => { load(); }, [load]);

  const openForm = (record?: any) => {
    setEditing(record || null);
    form.resetFields();
    if (record) {
      form.setFieldsValue({
        demand_date: dayjs(record.demand_date),
        warehouse_id: record.warehouse || undefined,
        note: record.note,
        lines: record.lines.map((l: any) => ({
          sku_id: l.sku, quantity: l.quantity,
          required_date: l.required_date ? dayjs(l.required_date) : undefined,
          note: l.note,
        })),
      });
    }
    setOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      demand_date: values.demand_date ? values.demand_date.format('YYYY-MM-DD') : null,
      warehouse_id: values.warehouse_id || null,
      note: values.note || '',
      lines: (values.lines || []).map((l: any) => ({
        sku_id: l.sku_id,
        quantity: l.quantity,
        required_date: l.required_date ? l.required_date.format('YYYY-MM-DD') : null,
        note: l.note || '',
      })),
    };
    try {
      if (editing) await demandApi.update(editing.id, payload);
      else await demandApi.create(payload);
      message.success(editing ? '需求已更新' : '需求已创建');
      setOpen(false);
      load();
    } catch (err: any) {
      message.error(err.message || '保存失败');
    }
  };

  const action = async (fn: () => Promise<any>, text: string) => {
    try {
      await fn();
      message.success(text);
      load();
    } catch (err: any) {
      message.error(err.message || '操作失败');
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 12 }}>
        <Select
          allowClear placeholder="状态" style={{ width: 140 }} value={status}
          onChange={(v) => setStatus(v)}
          options={Object.entries(STATUS_TAG).map(([value, meta]) => ({ value, label: meta.label }))}
        />
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
        <Permission required="production:demand:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openForm()}>新增需求</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id" size="small" loading={loading} dataSource={rows}
        columns={[
          { title: '需求单号', dataIndex: 'code', width: 160 },
          { title: '需求日期', dataIndex: 'demand_date', width: 120 },
          { title: '仓库', dataIndex: 'warehouse_name', width: 120, render: (v: string) => v || '全部' },
          { title: '状态', dataIndex: 'status', width: 100, render: (v: string, r: any) => statusTag(v, r.status_display) },
          { title: '明细行', dataIndex: 'line_count', width: 90 },
          { title: '备注', dataIndex: 'note', ellipsis: true },
          {
            title: '操作', width: 300, render: (_: any, r: any) => (
              <Space size="small" wrap>
                {r.status === 'draft' && (
                  <Permission required="production:demand:update">
                    <Button size="small" onClick={() => openForm(r)}>编辑</Button>
                  </Permission>
                )}
                {r.status === 'draft' && (
                  <Permission required="production:demand:status">
                    <Button size="small" icon={<CheckCircleOutlined />}
                      onClick={() => action(() => demandApi.activate(r.id), '需求已生效')}>生效</Button>
                  </Permission>
                )}
                {r.status === 'active' && (
                  <Permission required="production:demand:status">
                    <Button size="small" onClick={() => action(() => demandApi.close(r.id), '需求已关闭')}>关闭</Button>
                  </Permission>
                )}
                {['draft', 'active'].includes(r.status) && (
                  <Permission required="production:demand:status">
                    <Popconfirm title="取消该需求？" onConfirm={() => action(() => demandApi.cancel(r.id), '需求已取消')}>
                      <Button size="small" icon={<StopOutlined />}>取消</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {r.status === 'draft' && (
                  <Permission required="production:demand:delete">
                    <Popconfirm title="删除草稿需求？" onConfirm={() => action(() => demandApi.delete(r.id), '已删除')}>
                      <Button size="small" danger icon={<DeleteOutlined />} />
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={editing ? `编辑需求 ${editing.code}` : '新增独立需求'}
        open={open} onCancel={() => setOpen(false)} onOk={submit} width={720}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ lines: [{}] }}>
          <Row gutter={12}>
            <Col span={8}>
              <Form.Item name="demand_date" label="需求日期">
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="warehouse_id" label="需求仓库（留空=全部）">
                <Select allowClear placeholder="全部仓库">{warehouseOptions(warehouses)}</Select>
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="note" label="备注"><Input maxLength={300} /></Form.Item>
            </Col>
          </Row>
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <>
                {fields.map((field) => (
                  <Space key={field.key} align="baseline" style={{ display: 'flex', marginBottom: 8 }}>
                    <Form.Item
                      name={[field.name, 'sku_id']} label="SKU" rules={[{ required: true, message: '请选择 SKU' }]}
                      style={{ width: 260 }}
                    >
                      <SkuPicker />
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'quantity']} label="数量" rules={[{ required: true, message: '请输入数量' }]}
                    >
                      <InputNumber min={1} precision={0} style={{ width: 100 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'required_date']} label="需求日期">
                      <DatePicker style={{ width: 150 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'note']} label="行备注">
                      <Input style={{ width: 160 }} maxLength={300} />
                    </Form.Item>
                    <Button type="link" danger onClick={() => remove(field.name)}>删除</Button>
                  </Space>
                ))}
                <Button type="dashed" block icon={<PlusOutlined />} onClick={() => add({})}>添加明细</Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>
    </>
  );
};

// ------------------------------------------------------------------ 销售预测

const ForecastTab: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<string | undefined>();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await forecastApi.list({ status, page_size: 50 });
      setRows(res.data?.results || []);
    } catch (err: any) {
      message.error(err.message || '加载失败');
    }
    setLoading(false);
  }, [status]);

  useEffect(() => { load(); }, [load]);

  const openForm = (record?: any) => {
    setEditing(record || null);
    form.resetFields();
    if (record) {
      form.setFieldsValue({
        period: [dayjs(record.period_start), dayjs(record.period_end)],
        note: record.note,
        lines: record.lines.map((l: any) => ({ sku_id: l.sku, quantity: l.quantity, note: l.note })),
      });
    }
    setOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      period_start: values.period[0].format('YYYY-MM-DD'),
      period_end: values.period[1].format('YYYY-MM-DD'),
      note: values.note || '',
      lines: (values.lines || []).map((l: any) => ({
        sku_id: l.sku_id, quantity: l.quantity, note: l.note || '',
      })),
    };
    try {
      if (editing) await forecastApi.update(editing.id, payload);
      else await forecastApi.create(payload);
      message.success(editing ? '预测已更新' : '预测已创建');
      setOpen(false);
      load();
    } catch (err: any) {
      message.error(err.message || '保存失败');
    }
  };

  const action = async (fn: () => Promise<any>, text: string) => {
    try {
      await fn();
      message.success(text);
      load();
    } catch (err: any) {
      message.error(err.message || '操作失败');
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 12 }}>
        <Select
          allowClear placeholder="状态" style={{ width: 140 }} value={status}
          onChange={(v) => setStatus(v)}
          options={[
            { value: 'draft', label: '草稿' }, { value: 'active', label: '生效' },
            { value: 'closed', label: '已关闭' },
          ]}
        />
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
        <Permission required="production:forecast:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openForm()}>新增预测</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id" size="small" loading={loading} dataSource={rows}
        columns={[
          { title: '预测单号', dataIndex: 'code', width: 160 },
          {
            title: '预测期间', width: 210,
            render: (_: any, r: any) => `${r.period_start} ~ ${r.period_end}`,
          },
          { title: '状态', dataIndex: 'status', width: 100, render: (v: string, r: any) => statusTag(v, r.status_display) },
          { title: '明细行', dataIndex: 'line_count', width: 90 },
          { title: '备注', dataIndex: 'note', ellipsis: true },
          {
            title: '操作', width: 260, render: (_: any, r: any) => (
              <Space size="small" wrap>
                {r.status === 'draft' && (
                  <Permission required="production:forecast:update">
                    <Button size="small" onClick={() => openForm(r)}>编辑</Button>
                  </Permission>
                )}
                {r.status === 'draft' && (
                  <Permission required="production:forecast:status">
                    <Button size="small" icon={<CheckCircleOutlined />}
                      onClick={() => action(() => forecastApi.activate(r.id), '预测已生效')}>生效</Button>
                  </Permission>
                )}
                {r.status === 'active' && (
                  <Permission required="production:forecast:status">
                    <Button size="small" onClick={() => action(() => forecastApi.close(r.id), '预测已关闭')}>关闭</Button>
                  </Permission>
                )}
                {r.status === 'draft' && (
                  <Permission required="production:forecast:delete">
                    <Popconfirm title="删除草稿预测？" onConfirm={() => action(() => forecastApi.delete(r.id), '已删除')}>
                      <Button size="small" danger icon={<DeleteOutlined />} />
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={editing ? `编辑预测 ${editing.code}` : '新增销售预测'}
        open={open} onCancel={() => setOpen(false)} onOk={submit} width={680} destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ lines: [{}] }}>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="period" label="预测期间" rules={[{ required: true, message: '请选择期间' }]}>
                <RangePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="note" label="备注"><Input maxLength={300} /></Form.Item>
            </Col>
          </Row>
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <>
                {fields.map((field) => (
                  <Space key={field.key} align="baseline" style={{ display: 'flex', marginBottom: 8 }}>
                    <Form.Item
                      name={[field.name, 'sku_id']} label="SKU" rules={[{ required: true, message: '请选择 SKU' }]}
                      style={{ width: 280 }}
                    >
                      <SkuPicker />
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'quantity']} label="预测数量" rules={[{ required: true, message: '请输入数量' }]}
                    >
                      <InputNumber min={1} precision={0} style={{ width: 120 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'note']} label="行备注">
                      <Input style={{ width: 180 }} maxLength={300} />
                    </Form.Item>
                    <Button type="link" danger onClick={() => remove(field.name)}>删除</Button>
                  </Space>
                ))}
                <Button type="dashed" block icon={<PlusOutlined />} onClick={() => add({})}>添加明细</Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>
    </>
  );
};

// ------------------------------------------------------------------ MRP

const MrpTab: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [warehouseId, setWarehouseId] = useState<number | undefined>();
  const [horizon, setHorizon] = useState<number>(30);
  const [rows, setRows] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [meta, setMeta] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const run = async () => {
    setLoading(true);
    try {
      const res = await mrpApi.run({ warehouse_id: warehouseId, horizon_days: horizon });
      setRows(res.data?.rows || []);
      setSummary(res.data?.summary || null);
      setMeta({ as_of: res.data?.as_of, horizon_end: res.data?.horizon_end, warehouse: res.data?.warehouse_name });
    } catch (err: any) {
      message.error(err.message || 'MRP 运行失败');
    }
    setLoading(false);
  };

  const ACTION_TAG: Record<string, { label: string; color: string }> = {
    purchase: { label: '采购建议', color: 'orange' },
    produce: { label: '生产建议', color: 'blue' },
    none: { label: '无需补货', color: 'default' },
  };

  return (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Select
          allowClear placeholder="仓库（留空=默认仓）" style={{ width: 220 }}
          value={warehouseId} onChange={(v) => setWarehouseId(v)}
        >
          {warehouseOptions(warehouses)}
        </Select>
        <span>展望天数</span>
        <InputNumber min={1} max={365} value={horizon} onChange={(v) => setHorizon(Number(v) || 30)} />
        <Permission required="production:mrp:run">
          <Button type="primary" icon={<PlayCircleOutlined />} loading={loading} onClick={run}>运行 MRP</Button>
        </Permission>
      </Space>
      {meta && (
        <Alert
          style={{ marginBottom: 12 }} type="info" showIcon
          message={`展望窗：${meta.as_of} ~ ${meta.horizon_end}，仓库：${meta.warehouse || '默认仓'}`}
        />
      )}
      {summary && (
        <Row gutter={12} style={{ marginBottom: 12 }}>
          <Col span={6}><Card size="small"><Statistic title="建议 SKU" value={summary.total} /></Card></Col>
          <Col span={6}><Card size="small"><Statistic title="采购建议" value={summary.purchase} valueStyle={{ color: '#fa8c16' }} /></Card></Col>
          <Col span={6}><Card size="small"><Statistic title="生产建议" value={summary.produce} valueStyle={{ color: '#1677ff' }} /></Card></Col>
          <Col span={6}><Card size="small"><Statistic title="无需补货" value={summary.none} /></Card></Col>
        </Row>
      )}
      <Table
        rowKey="sku_id" size="small" dataSource={rows} pagination={{ pageSize: 20 }}
        columns={[
          { title: 'SKU', dataIndex: 'sku_code', width: 140 },
          { title: '商品', dataIndex: 'product_title', ellipsis: true },
          { title: '毛需求', dataIndex: 'gross_qty', width: 90 },
          {
            title: '需求构成', width: 200,
            render: (_: any, r: any) =>
              `独立 ${r.demand_qty} / 预测 ${r.forecast_qty} / 在制 ${r.production_qty}`,
          },
          { title: '在库', dataIndex: 'on_hand', width: 80 },
          {
            title: '在途', width: 140,
            render: (_: any, r: any) => `${r.in_transit}（采购 ${r.in_transit_purchase} / 在制 ${r.in_transit_production}）`,
          },
          { title: '安全库存', dataIndex: 'safety_qty', width: 90 },
          {
            title: '净需求', dataIndex: 'net_qty', width: 90,
            render: (v: number) => <strong>{v}</strong>,
          },
          {
            title: '建议', dataIndex: 'action', width: 110,
            render: (v: string) => {
              const meta2 = ACTION_TAG[v] || ACTION_TAG.none;
              return <Tag color={meta2.color}>{meta2.label}</Tag>;
            },
          },
        ]}
      />
    </>
  );
};

// ------------------------------------------------------------------ 资源排程

const ResourceTab: React.FC<{ warehouses: any[] }> = ({ warehouses }) => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [assignOpen, setAssignOpen] = useState(false);
  const [assignTarget, setAssignTarget] = useState<any>(null);
  const [orders, setOrders] = useState<any[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [schedule, setSchedule] = useState<any>(null);
  const [form] = Form.useForm();
  const [assignForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await resourceApi.list({ page_size: 100 });
      setRows(res.data?.results || []);
    } catch (err: any) {
      message.error(err.message || '加载失败');
    }
    setLoading(false);
  }, []);

  useEffect(() => { load(); }, [load]);

  const openForm = (record?: any) => {
    setEditing(record || null);
    form.resetFields();
    if (record) {
      form.setFieldsValue({
        name: record.name, daily_capacity: record.daily_capacity,
        resource_type: record.resource_type, warehouse_id: record.warehouse || undefined,
        note: record.note, is_active: record.is_active,
      });
    }
    setOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing) await resourceApi.update(editing.id, values);
      else await resourceApi.create(values);
      message.success(editing ? '资源已更新' : '资源已创建');
      setOpen(false);
      load();
    } catch (err: any) {
      message.error(err.message || '保存失败');
    }
  };

  const openAssign = async (resource: any) => {
    setAssignTarget(resource);
    assignForm.resetFields();
    setAssignOpen(true);
    try {
      const res = await productionOrderApi.list({ page_size: 100 });
      const list = (res.data?.results || []).filter(
        (o: any) => ['draft', 'confirmed', 'in_progress'].includes(o.status),
      );
      setOrders(list);
    } catch {
      setOrders([]);
    }
  };

  const submitAssign = async () => {
    const values = await assignForm.validateFields();
    try {
      await resourceApi.assign(assignTarget.id, {
        order_id: values.order_id,
        start_date: values.range[0].format('YYYY-MM-DD'),
        end_date: values.range[1].format('YYYY-MM-DD'),
        hours_per_day: values.hours_per_day,
        note: values.note || '',
      });
      message.success('排程成功');
      setAssignOpen(false);
      load();
    } catch (err: any) {
      message.error(err.message || '排程失败');
    }
  };

  const openSchedule = async (resource: any) => {
    try {
      const res = await resourceApi.schedule(resource.id);
      setSchedule(res.data);
      setDrawerOpen(true);
    } catch (err: any) {
      message.error(err.message || '加载负荷失败');
    }
  };

  const unassign = async (assignmentId: number) => {
    try {
      await resourceApi.unassign(assignmentId);
      message.success('已取消排程');
      if (schedule) {
        const res = await resourceApi.schedule(schedule.resource_id);
        setSchedule(res.data);
      }
      load();
    } catch (err: any) {
      message.error(err.message || '操作失败');
    }
  };

  const toggleActive = async (resource: any) => {
    try {
      await resourceApi.update(resource.id, { is_active: !resource.is_active });
      message.success(resource.is_active ? '资源已停用' : '资源已启用');
      load();
    } catch (err: any) {
      message.error(err.message || '操作失败');
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 12 }}>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
        <Permission required="production:resource:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openForm()}>新增资源</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id" size="small" loading={loading} dataSource={rows}
        columns={[
          { title: '编码', dataIndex: 'code', width: 140 },
          { title: '名称', dataIndex: 'name' },
          { title: '类型', dataIndex: 'resource_type_display', width: 100 },
          { title: '日产能(小时)', dataIndex: 'daily_capacity', width: 120 },
          { title: '仓库', dataIndex: 'warehouse_name', width: 120, render: (v: string) => v || '-' },
          { title: '占用数', dataIndex: 'assignment_count', width: 90 },
          {
            title: '状态', dataIndex: 'is_active', width: 90,
            render: (v: boolean) => (v ? <Tag color="success">启用</Tag> : <Tag>停用</Tag>),
          },
          {
            title: '操作', width: 300, render: (_: any, r: any) => (
              <Space size="small" wrap>
                <Permission required="production:resource:assign">
                  <Button size="small" icon={<ScheduleOutlined />} onClick={() => openAssign(r)}>排期</Button>
                </Permission>
                <Button size="small" onClick={() => openSchedule(r)}>负荷</Button>
                <Permission required="production:resource:update">
                  <Button size="small" onClick={() => openForm(r)}>编辑</Button>
                  <Button size="small" onClick={() => toggleActive(r)}>{r.is_active ? '停用' : '启用'}</Button>
                </Permission>
                <Permission required="production:resource:delete">
                  <Popconfirm title="删除该资源？" onConfirm={async () => {
                    try {
                      await resourceApi.delete(r.id);
                      message.success('已删除');
                      load();
                    } catch (err: any) {
                      message.error(err.message || '删除失败');
                    }
                  }}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? `编辑资源 ${editing.code}` : '新增产能资源'}
        open={open} onCancel={() => setOpen(false)} onOk={submit} destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ resource_type: 'machine', daily_capacity: 8 }}>
          <Form.Item name="name" label="资源名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input maxLength={100} />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="resource_type" label="类型">
                <Select>
                  <Option value="machine">设备</Option>
                  <Option value="labor">人力</Option>
                  <Option value="other">其他</Option>
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="daily_capacity" label="日产能（小时）" rules={[{ required: true, message: '请输入产能' }]}>
                <InputNumber min={0.01} step={0.5} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="warehouse_id" label="所属仓库">
            <Select allowClear placeholder="不限">{warehouseOptions(warehouses)}</Select>
          </Form.Item>
          <Form.Item name="note" label="备注"><Input maxLength={300} /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`资源排期${assignTarget ? ` - ${assignTarget.name}` : ''}`}
        open={assignOpen} onCancel={() => setAssignOpen(false)} onOk={submitAssign} destroyOnClose
      >
        <Form form={assignForm} layout="vertical">
          <Form.Item name="order_id" label="生产单" rules={[{ required: true, message: '请选择生产单' }]}>
            <Select showSearch optionFilterProp="label" placeholder="选择生产单">
              {orders.map((o: any) => (
                <Option key={o.id} value={o.id} label={`${o.code} ${o.sku_code}`}>
                  {o.code} · {o.sku_code} × {o.quantity}（{o.status_display}）
                </Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="range" label="占用区间" rules={[{ required: true, message: '请选择区间' }]}>
            <RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="hours_per_day" label="日投入工时" rules={[{ required: true, message: '请输入工时' }]}
            initialValue={8}>
            <InputNumber min={0.01} step={0.5} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input maxLength={300} /></Form.Item>
        </Form>
        {assignTarget && (
          <Alert
            type="info" showIcon
            message={`日产能 ${assignTarget.daily_capacity} 小时，按日累计占用不得超过产能`}
          />
        )}
      </Modal>

      <Drawer
        title={`资源负荷${schedule ? ` - ${schedule.name}` : ''}`}
        open={drawerOpen} onClose={() => setDrawerOpen(false)} width={720}
      >
        {schedule && (
          <>
            <Alert
              style={{ marginBottom: 12 }} type="info" showIcon
              message={`日产能 ${schedule.daily_capacity} 小时`}
            />
            <Table
              rowKey="date" size="small" dataSource={schedule.daily_loads} pagination={{ pageSize: 10 }}
              columns={[
                { title: '日期', dataIndex: 'date', width: 140 },
                {
                  title: '占用工时', dataIndex: 'used', width: 120,
                  render: (v: any) => {
                    const over = Number(v) > Number(schedule.daily_capacity);
                    return <span style={{ color: over ? '#cf1322' : undefined }}>{v}</span>;
                  },
                },
                { title: '生产单', dataIndex: 'orders', render: (v: string[]) => (v || []).join('，') },
              ]}
            />
            <Table
              style={{ marginTop: 16 }} rowKey="id" size="small"
              dataSource={schedule.assignments} pagination={false}
              columns={[
                { title: '生产单', dataIndex: 'order_code', width: 150 },
                { title: 'SKU', dataIndex: 'sku_code', width: 120 },
                { title: '开始', dataIndex: 'start_date', width: 120 },
                { title: '结束', dataIndex: 'end_date', width: 120 },
                { title: '日工时', dataIndex: 'hours_per_day', width: 90 },
                {
                  title: '操作', width: 90, render: (_: any, r: any) => (
                    <Permission required="production:resource:unassign">
                      <Popconfirm title="取消该排程？" onConfirm={() => unassign(r.id)}>
                        <Button size="small" danger>取消</Button>
                      </Popconfirm>
                    </Permission>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>
    </>
  );
};

const TAB_ROUTES: Record<string, string> = {
  demand: '/production/demands',
  forecast: '/production/forecasts',
  mrp: '/production/mrp',
  resource: '/production/resources',
};

const ROUTE_TABS: Record<string, string> = Object.fromEntries(
  Object.entries(TAB_ROUTES).map(([key, path]) => [path, key]),
);

const ProductionPlanning: React.FC = () => {
  const warehouses = useWarehouses();
  const location = useLocation();
  const navigate = useNavigate();
  const activeKey = ROUTE_TABS[location.pathname.replace(/\/+$/, '')] || 'demand';
  return (
    <Card>
      <Tabs
        activeKey={activeKey}
        onChange={key => navigate(TAB_ROUTES[key] || '/production/demands')}
        items={[
          { key: 'demand', label: '独立需求', children: <DemandTab warehouses={warehouses} /> },
          { key: 'forecast', label: '销售预测', children: <ForecastTab /> },
          { key: 'mrp', label: 'MRP 净需求', children: <MrpTab warehouses={warehouses} /> },
          { key: 'resource', label: '资源排程', children: <ResourceTab warehouses={warehouses} /> },
        ]}
      />
    </Card>
  );
};

export default ProductionPlanning;
