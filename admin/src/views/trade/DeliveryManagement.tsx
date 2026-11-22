// M6-2 提货管理：提货单（派车/装货/过磅/签收）与提货计划
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import {
  CarOutlined, CheckCircleOutlined, DashboardOutlined, DeleteOutlined,
  EditOutlined, EyeOutlined, PlusOutlined, ReloadOutlined, SendOutlined,
  StopOutlined,
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const ORDER_STATUS: Record<string, { label: string; color: string }> = {
  planned: { label: '已计划', color: 'default' },
  dispatched: { label: '已派车', color: 'processing' },
  weighing_in: { label: '进场过磅', color: 'orange' },
  loading: { label: '装货中', color: 'blue' },
  weighing_out: { label: '出场过磅', color: 'orange' },
  signed: { label: '已签收', color: 'green' },
  settled: { label: '已结算', color: 'cyan' },
  closed: { label: '已关闭', color: 'default' },
  cancelled: { label: '已取消', color: 'red' },
};

const PLAN_STATUS: Record<string, { label: string; color: string }> = {
  planned: { label: '已计划', color: 'default' },
  confirmed: { label: '已确认', color: 'processing' },
  executing: { label: '执行中', color: 'blue' },
  completed: { label: '已完成', color: 'green' },
  cancelled: { label: '已取消', color: 'red' },
};

const TICKET_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待称重', color: 'default' },
  weighed_in: { label: '已进场地磅', color: 'orange' },
  weighed_out: { label: '已出场过磅', color: 'blue' },
  confirmed: { label: '已确认', color: 'green' },
  voided: { label: '已作废', color: 'red' },
};

const TRANSPORT_STATUS: Record<string, { label: string; color: string }> = {
  dispatched: { label: '已派车', color: 'processing' },
  loaded: { label: '已装货', color: 'blue' },
  in_transit: { label: '在途', color: 'orange' },
  delivered: { label: '已送达', color: 'green' },
  settled: { label: '已结算', color: 'cyan' },
  cancelled: { label: '已取消', color: 'red' },
};

const fmt = (value?: Dayjs | null) => (value ? value.format('YYYY-MM-DD') : null);
const day = (value?: string | null) => (value ? dayjs(value) : undefined);
const tag = (map: Record<string, { label: string; color: string }>, status: string, display?: string) => (
  <Tag color={map[status]?.color || 'default'}>{display || map[status]?.label || status || '-'}</Tag>
);

const DeliveryManagement: React.FC = () => {
  const [meta, setMeta] = useState<any>({});
  const [contracts, setContracts] = useState<any[]>([]);

  const [orders, setOrders] = useState<any[]>([]);
  const [orderCount, setOrderCount] = useState(0);
  const [orderPage, setOrderPage] = useState(1);
  const [orderLoading, setOrderLoading] = useState(false);
  const [orderFilter, setOrderFilter] = useState<Record<string, any>>({});
  const [orderKeyword, setOrderKeyword] = useState('');

  const [plans, setPlans] = useState<any[]>([]);
  const [planCount, setPlanCount] = useState(0);
  const [planPage, setPlanPage] = useState(1);
  const [planLoading, setPlanLoading] = useState(false);
  const [planFilter, setPlanFilter] = useState<Record<string, any>>({});
  const [planKeyword, setPlanKeyword] = useState('');

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [orderOpen, setOrderOpen] = useState(false);
  const [editingOrder, setEditingOrder] = useState<any>(null);
  const [orderForm] = Form.useForm();
  const [contractSkus, setContractSkus] = useState<any[]>([]);
  const [contractPlans, setContractPlans] = useState<any[]>([]);

  const [planOpen, setPlanOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState<any>(null);
  const [planForm] = Form.useForm();

  const [weighInOpen, setWeighInOpen] = useState(false);
  const [weighInForm] = Form.useForm();
  const [weighOutOpen, setWeighOutOpen] = useState(false);
  const [weighOutForm] = Form.useForm();

  const [transportOpen, setTransportOpen] = useState(false);
  const [transportForm] = Form.useForm();
  const [transportCarrier, setTransportCarrier] = useState<number | undefined>();

  const contractOptions = useMemo(
    () => contracts.map((c) => ({
      value: c.id,
      label: `${c.doc_no} ${c.partner_name || ''}`,
      uom: c.uom,
      uom_symbol: c.uom_symbol,
    })),
    [contracts],
  );
  const skuOptions = useMemo(
    () => (meta.skus || []).map((s: any) => ({
      label: `${s.code} ${s.name}`, value: s.id,
    })),
    [meta],
  );
  const uomOptions = useMemo(
    () => (meta.uoms || []).map((u: any) => ({
      label: `${u.symbol} ${u.name}`, value: u.id,
    })),
    [meta],
  );
  const warehouseOptions = useMemo(
    () => (meta.warehouses || []).map((w: any) => ({
      label: `${w.code || ''} ${w.name}${w.is_default ? '（默认）' : ''}`, value: w.id,
    })),
    [meta],
  );
  const deviceOptions = useMemo(
    () => (meta.weigh_devices || []).map((d: any) => ({
      label: `${d.code} ${d.name}`, value: d.id,
    })),
    [meta],
  );
  const carrierOptions = useMemo(
    () => (meta.carriers || []).map((c: any) => ({
      label: `${c.code || ''} ${c.name}`, value: c.id,
    })),
    [meta],
  );
  const carrierVehicles = useMemo(
    () => (meta.vehicles || []).filter((v: any) => !transportCarrier || v.carrier_id === transportCarrier),
    [meta, transportCarrier],
  );
  const carrierDrivers = useMemo(
    () => (meta.drivers || []).filter((d: any) => !transportCarrier || d.carrier_id === transportCarrier),
    [meta, transportCarrier],
  );

  const loadBase = async () => {
    try {
      const [metaRes, contractRes] = await Promise.all([
        tradeApi.meta(),
        tradeApi.contracts({ page_size: 200, status: 'active,executing' }),
      ]);
      setMeta(metaRes.data || {});
      setContracts(contractRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const loadOrders = async (p = 1, f = orderFilter, q = orderKeyword) => {
    setOrderLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.deliveryOrders(params);
      setOrders(res.data?.results || []);
      setOrderCount(res.data?.count || 0);
      setOrderPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载提货单失败');
    } finally {
      setOrderLoading(false);
    }
  };

  const loadPlans = async (p = 1, f = planFilter, q = planKeyword) => {
    setPlanLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.deliveryPlans(params);
      setPlans(res.data?.results || []);
      setPlanCount(res.data?.count || 0);
      setPlanPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载提货计划失败');
    } finally {
      setPlanLoading(false);
    }
  };

  useEffect(() => {
    loadBase();
    loadOrders(1);
    loadPlans(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshDetail = async () => {
    if (!detail) return;
    try {
      const res = await tradeApi.deliveryOrder(detail.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '刷新详情失败');
    }
  };

  const openOrderCreate = () => {
    setEditingOrder(null);
    orderForm.resetFields();
    setContractSkus([]);
    setContractPlans([]);
    orderForm.setFieldsValue({ doc_date: dayjs(), transport_mode: 'road', planned_qty: 0 });
    setOrderOpen(true);
  };

  const onOrderContractChange = async (contractId: number) => {
    orderForm.setFieldsValue({ sku_id: undefined, plan_id: undefined, uom_id: undefined });
    setContractSkus([]);
    setContractPlans([]);
    if (!contractId) return;
    const option = contractOptions.find((c) => c.value === contractId);
    if (option?.uom) orderForm.setFieldsValue({ uom_id: option.uom });
    try {
      const [detailRes, planRes] = await Promise.all([
        tradeApi.contract(contractId),
        tradeApi.deliveryPlans({ contract_id: contractId, page_size: 100 }),
      ]);
      setContractSkus(detailRes.data?.lines || []);
      setContractPlans(planRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载合同明细失败');
    }
  };

  const openOrderEdit = async (record: any) => {
    try {
      const res = await tradeApi.deliveryOrder(record.id);
      const data = res.data;
      setEditingOrder(data);
      setContractSkus([]);
      setContractPlans([]);
      orderForm.resetFields();
      orderForm.setFieldsValue({
        contract_id: data.contract,
        sku_id: data.sku,
        warehouse_id: data.warehouse,
        plan_id: data.plan || undefined,
        planned_qty: Number(data.planned_qty),
        uom_id: data.uom || undefined,
        doc_date: day(data.doc_date),
        transport_mode: data.transport_mode,
        load_place: data.load_place,
        unload_place: data.unload_place,
        note: data.note,
      });
      const [detailRes, planRes] = await Promise.all([
        tradeApi.contract(data.contract),
        tradeApi.deliveryPlans({ contract_id: data.contract, page_size: 100 }),
      ]);
      setContractSkus(detailRes.data?.lines || []);
      setContractPlans(planRes.data?.results || []);
      setOrderOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载提货单失败');
    }
  };

  const submitOrder = async () => {
    const values = await orderForm.validateFields();
    try {
      if (editingOrder) {
        await tradeApi.updateDeliveryOrder(editingOrder.id, {
          warehouse_id: values.warehouse_id,
          plan_id: values.plan_id ?? null,
          planned_qty: values.planned_qty,
          uom_id: values.uom_id ?? null,
          doc_date: fmt(values.doc_date),
          transport_mode: values.transport_mode,
          load_place: values.load_place || '',
          unload_place: values.unload_place || '',
          note: values.note || '',
        });
        message.success('提货单已更新');
      } else {
        await tradeApi.createDeliveryOrder({
          contract_id: values.contract_id,
          sku_id: values.sku_id,
          warehouse_id: values.warehouse_id,
          plan_id: values.plan_id ?? null,
          planned_qty: values.planned_qty,
          uom_id: values.uom_id ?? null,
          doc_date: fmt(values.doc_date),
          transport_mode: values.transport_mode,
          load_place: values.load_place || '',
          unload_place: values.unload_place || '',
          note: values.note || '',
        });
        message.success('提货单已创建');
      }
      setOrderOpen(false);
      loadOrders(editingOrder ? orderPage : 1);
      loadPlans(planPage);
      if (detail) refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openPlanCreate = () => {
    setEditingPlan(null);
    planForm.resetFields();
    planForm.setFieldsValue({ planned_date: dayjs(), planned_qty: 0 });
    setPlanOpen(true);
  };

  const openPlanEdit = (record: any) => {
    setEditingPlan(record);
    planForm.resetFields();
    planForm.setFieldsValue({
      contract_id: record.contract,
      period: record.period,
      planned_qty: Number(record.planned_qty),
      planned_date: day(record.planned_date),
      note: record.note,
    });
    setPlanOpen(true);
  };

  const submitPlan = async () => {
    const values = await planForm.validateFields();
    try {
      if (editingPlan) {
        await tradeApi.updateDeliveryPlan(editingPlan.id, {
          period: values.period,
          planned_qty: values.planned_qty,
          planned_date: fmt(values.planned_date),
          note: values.note || '',
        });
        message.success('提货计划已更新');
      } else {
        await tradeApi.createDeliveryPlan({
          contract_id: values.contract_id,
          period: values.period,
          planned_qty: values.planned_qty,
          planned_date: fmt(values.planned_date),
          note: values.note || '',
        });
        message.success('提货计划已创建');
      }
      setPlanOpen(false);
      loadPlans(editingPlan ? planPage : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const planAction = async (record: any, action: string, label: string) => {
    try {
      await tradeApi.deliveryPlanAction(record.id, action);
      message.success(`${label}成功`);
      loadPlans(planPage);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const removePlan = async (record: any) => {
    try {
      await tradeApi.deleteDeliveryPlan(record.id);
      message.success('提货计划已删除');
      loadPlans(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const removeOrder = async (record: any) => {
    try {
      await tradeApi.deleteDeliveryOrder(record.id);
      message.success('提货单已删除');
      loadOrders(1);
      if (detail?.id === record.id) setDetailOpen(false);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    setDetailLoading(true);
    try {
      const res = await tradeApi.deliveryOrder(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    } finally {
      setDetailLoading(false);
    }
  };

  const orderAction = async (action: string, label: string) => {
    if (!detail) return;
    try {
      const res = await tradeApi.deliveryOrderAction(detail.id, action);
      setDetail(res.data);
      message.success(`${label}成功`);
      loadOrders(orderPage);
      loadPlans(planPage);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openWeighIn = () => {
    weighInForm.resetFields();
    weighInForm.setFieldsValue({ plate_no: '' });
    setWeighInOpen(true);
  };

  const submitWeighIn = async () => {
    if (!detail) return;
    const values = await weighInForm.validateFields();
    try {
      await tradeApi.deliveryWeighIn(detail.id, {
        gross_weight: values.gross_weight,
        device_id: values.device_id ?? null,
        plate_no: values.plate_no || '',
        ticket_no: values.ticket_no || '',
      });
      message.success('进场过磅已录入');
      setWeighInOpen(false);
      refreshDetail();
      loadOrders(orderPage);
    } catch (e: any) {
      message.error(e?.message || '录入失败');
    }
  };

  const openWeighOut = () => {
    weighOutForm.resetFields();
    setWeighOutOpen(true);
  };

  const submitWeighOut = async () => {
    if (!detail) return;
    const values = await weighOutForm.validateFields();
    try {
      await tradeApi.deliveryWeighOut(detail.id, { tare_weight: values.tare_weight });
      message.success('出场过磅已录入');
      setWeighOutOpen(false);
      refreshDetail();
      loadOrders(orderPage);
    } catch (e: any) {
      message.error(e?.message || '录入失败');
    }
  };

  const openTransport = () => {
    transportForm.resetFields();
    setTransportCarrier(undefined);
    transportForm.setFieldsValue({ freight_rate: 0 });
    setTransportOpen(true);
  };

  const submitTransport = async () => {
    if (!detail) return;
    const values = await transportForm.validateFields();
    try {
      await tradeApi.createTransportOrder({
        delivery_order_id: detail.id,
        carrier_id: values.carrier_id,
        vehicle_id: values.vehicle_id,
        driver_id: values.driver_id,
        freight_rate: values.freight_rate ?? 0,
        freight_bearer: values.freight_bearer || undefined,
        note: values.note || '',
      });
      message.success('派车单已创建');
      setTransportOpen(false);
      refreshDetail();
    } catch (e: any) {
      message.error(e?.message || '派车失败');
    }
  };

  const orderColumns = [
    { title: '提货单号', dataIndex: 'doc_no', width: 150 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '客户', dataIndex: 'partner_name', ellipsis: true },
    { title: '仓库', dataIndex: 'warehouse_name', width: 130 },
    {
      title: '物料', ellipsis: true,
      render: (_: any, row: any) => `${row.sku_code || ''} ${row.sku_name || ''}`,
    },
    {
      title: '计划量', dataIndex: 'planned_qty', width: 120, align: 'right' as const,
      render: (v: any, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    { title: '实提量', dataIndex: 'actual_qty', width: 110, align: 'right' as const, render: money },
    { title: '运输方式', dataIndex: 'transport_mode_display', width: 100 },
    {
      title: '状态', dataIndex: 'status', width: 110,
      render: (v: string, row: any) => tag(ORDER_STATUS, v, row.status_display),
    },
    { title: '单据日期', dataIndex: 'doc_date', width: 110 },
    {
      title: '操作', width: 190, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space size={4}>
          <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(row)}>查看</Button>
          {row.status === 'planned' && (
            <Permission required="trade:delivery:update">
              <Button size="small" icon={<EditOutlined />} onClick={() => openOrderEdit(row)}>编辑</Button>
            </Permission>
          )}
          {row.status === 'planned' && (
            <Permission required="trade:delivery:delete">
              <Popconfirm title="删除该提货单？" onConfirm={() => removeOrder(row)}>
                <Button size="small" danger icon={<DeleteOutlined />} />
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  const planColumns = [
    { title: '合同', dataIndex: 'contract_no', width: 160 },
    { title: '客户', dataIndex: 'partner_name', ellipsis: true },
    { title: '计划期', dataIndex: 'period', width: 110 },
    {
      title: '计划数量', dataIndex: 'planned_qty', width: 130, align: 'right' as const,
      render: (v: any, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    { title: '计划日期', dataIndex: 'planned_date', width: 120 },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(PLAN_STATUS, v, row.status_display),
    },
    { title: '备注', dataIndex: 'note', ellipsis: true },
    {
      title: '操作', width: 220,
      render: (_: any, row: any) => (
        <Space size={4}>
          {row.status === 'planned' && (
            <Permission required="trade:delivery:plan">
              <Button size="small" type="primary" onClick={() => planAction(row, 'confirm', '确认')}>确认</Button>
              <Button size="small" icon={<EditOutlined />} onClick={() => openPlanEdit(row)}>编辑</Button>
            </Permission>
          )}
          {['planned', 'confirmed'].includes(row.status) && (
            <Permission required="trade:delivery:plan">
              <Popconfirm title="取消该提货计划？" onConfirm={() => planAction(row, 'cancel', '取消')}>
                <Button size="small" icon={<StopOutlined />}>取消</Button>
              </Popconfirm>
            </Permission>
          )}
          {row.status === 'planned' && (
            <Permission required="trade:delivery:plan">
              <Popconfirm title="删除该提货计划？" onConfirm={() => removePlan(row)}>
                <Button size="small" danger icon={<DeleteOutlined />} />
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  const ordersTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="单号/合同/客户/物料"
          style={{ width: 240 }}
          value={orderKeyword}
          onChange={(e) => setOrderKeyword(e.target.value)}
          onSearch={() => loadOrders(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 140 }}
          options={Object.entries(ORDER_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...orderFilter, status: value };
            setOrderFilter(next);
            loadOrders(1, next);
          }}
        />
        <Select
          allowClear showSearch optionFilterProp="label" placeholder="合同"
          style={{ width: 240 }}
          options={contractOptions}
          onChange={(value) => {
            const next = { ...orderFilter, contract_id: value };
            setOrderFilter(next);
            loadOrders(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadOrders(orderPage)}>刷新</Button>
        <Permission required="trade:delivery:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openOrderCreate}>新建提货单</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={orderLoading}
        columns={orderColumns}
        dataSource={orders}
        scroll={{ x: 1500 }}
        pagination={{
          current: orderPage, total: orderCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadOrders(p),
        }}
      />
    </>
  );

  const plansTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="合同号/客户/计划期"
          style={{ width: 240 }}
          value={planKeyword}
          onChange={(e) => setPlanKeyword(e.target.value)}
          onSearch={() => loadPlans(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 140 }}
          options={Object.entries(PLAN_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...planFilter, status: value };
            setPlanFilter(next);
            loadPlans(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadPlans(planPage)}>刷新</Button>
        <Permission required="trade:delivery:plan">
          <Button type="primary" icon={<PlusOutlined />} onClick={openPlanCreate}>新建提货计划</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={planLoading}
        columns={planColumns}
        dataSource={plans}
        scroll={{ x: 1100 }}
        pagination={{
          current: planPage, total: planCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadPlans(p),
        }}
      />
    </>
  );

  const detailActions = detail ? (
    <Space style={{ marginBottom: 12 }} wrap>
      {detail.status === 'planned' && (
        <Permission required="trade:logistics:dispatch">
          <Button icon={<CarOutlined />} onClick={openTransport}>创建派车单</Button>
          <Button type="primary" icon={<SendOutlined />} onClick={() => orderAction('dispatch', '派车')}>派车</Button>
        </Permission>
      )}
      {['dispatched', 'weighing_in'].includes(detail.status) && (
        <Permission required="trade:delivery:status">
          <Button onClick={() => orderAction('load', '装货')}>开始装货</Button>
        </Permission>
      )}
      {['planned', 'dispatched', 'weighing_in', 'loading'].includes(detail.status) && (
        <Permission required="trade:delivery:weigh">
          <Button icon={<DashboardOutlined />} onClick={openWeighIn}>进场过磅</Button>
        </Permission>
      )}
      {['dispatched', 'weighing_in', 'loading', 'weighing_out'].includes(detail.status) && (
        <Permission required="trade:delivery:weigh">
          <Button icon={<DashboardOutlined />} onClick={openWeighOut}>出场过磅</Button>
        </Permission>
      )}
      {['weighing_in', 'weighing_out'].includes(detail.status) && (
        <Permission required="trade:delivery:status">
          <Button type="primary" icon={<CheckCircleOutlined />} onClick={() => orderAction('sign', '签收')}>签收</Button>
        </Permission>
      )}
      {['signed', 'settled'].includes(detail.status) && (
        <Permission required="trade:delivery:status">
          <Button onClick={() => orderAction('close', '关闭')}>关闭</Button>
        </Permission>
      )}
      {!['signed', 'settled', 'closed', 'cancelled'].includes(detail.status) && (
        <Permission required="trade:delivery:status">
          <Popconfirm title="作废后不可恢复，确认？" onConfirm={() => orderAction('cancel', '取消')}>
            <Button danger icon={<StopOutlined />}>取消提货</Button>
          </Popconfirm>
        </Permission>
      )}
      <Button icon={<ReloadOutlined />} onClick={refreshDetail}>刷新</Button>
    </Space>
  ) : null;

  return (
    <div>
      <Tabs
        defaultActiveKey="orders"
        items={[
          { key: 'orders', label: '提货单', children: ordersTab },
          { key: 'plans', label: '提货计划', children: plansTab },
        ]}
      />

      <Drawer
        title={detail ? `提货单 ${detail.doc_no}` : '提货单详情'}
        open={detailOpen}
        width={1000}
        onClose={() => setDetailOpen(false)}
        loading={detailLoading}
      >
        {detail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="合同">{detail.contract_no}</Descriptions.Item>
              <Descriptions.Item label="状态">{tag(ORDER_STATUS, detail.status, detail.status_display)}</Descriptions.Item>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="仓库">{detail.warehouse_name}</Descriptions.Item>
              <Descriptions.Item label="物料">{detail.sku_code} {detail.sku_name}</Descriptions.Item>
              <Descriptions.Item label="提货计划期">{detail.plan_period || '-'}</Descriptions.Item>
              <Descriptions.Item label="计划量">
                {money(detail.planned_qty)} {detail.uom_symbol}
              </Descriptions.Item>
              <Descriptions.Item label="实提量">{money(detail.actual_qty || 0)} {detail.uom_symbol}</Descriptions.Item>
              <Descriptions.Item label="运输方式">{detail.transport_mode_display}</Descriptions.Item>
              <Descriptions.Item label="装货地">{detail.load_place || '-'}</Descriptions.Item>
              <Descriptions.Item label="卸货地">{detail.unload_place || '-'}</Descriptions.Item>
              <Descriptions.Item label="单据日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="备注" span={3}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            {detailActions}

            <Tabs
              items={[
                {
                  key: 'transport',
                  label: `派车单（${(detail.transport_orders || []).length}）`,
                  children: (
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={detail.transport_orders || []}
                      columns={[
                        { title: '派车单号', dataIndex: 'doc_no', width: 150 },
                        { title: '承运商', dataIndex: 'carrier_name' },
                        { title: '车牌', dataIndex: 'plate_no', width: 110 },
                        { title: '司机', dataIndex: 'driver_name', width: 100 },
                        { title: '运费', dataIndex: 'freight_amount', align: 'right', render: money },
                        {
                          title: '状态', dataIndex: 'status', width: 100,
                          render: (v: string, r: any) => tag(TRANSPORT_STATUS, v, r.status_display),
                        },
                      ]}
                    />
                  ),
                },
                {
                  key: 'tickets',
                  label: `磅单（${(detail.weigh_tickets || []).length}）`,
                  children: (
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={detail.weigh_tickets || []}
                      columns={[
                        { title: '磅单号', dataIndex: 'ticket_no', width: 150 },
                        { title: '车牌', dataIndex: 'plate_no', width: 110 },
                        { title: '毛重', dataIndex: 'gross_weight', align: 'right', render: money },
                        { title: '皮重', dataIndex: 'tare_weight', align: 'right', render: money },
                        { title: '净重', dataIndex: 'net_weight', align: 'right', render: money },
                        {
                          title: '状态', dataIndex: 'status', width: 110,
                          render: (v: string, r: any) => tag(TICKET_STATUS, v, r.status_display),
                        },
                      ]}
                    />
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title={editingOrder ? `编辑提货单 ${editingOrder.doc_no}` : '新建提货单'}
        open={orderOpen}
        width={820}
        onCancel={() => setOrderOpen(false)}
        onOk={submitOrder}
        okText="保存"
        destroyOnClose
      >
        <Form form={orderForm} layout="vertical">
          <Space style={{ width: '100%' }} size={12} wrap>
            <Form.Item name="contract_id" label="合同" rules={[{ required: true }]} style={{ width: 280 }}>
              <Select
                showSearch optionFilterProp="label"
                options={contractOptions}
                disabled={!!editingOrder}
                onChange={onOrderContractChange}
              />
            </Form.Item>
            <Form.Item name="sku_id" label="物料" rules={[{ required: true }]} style={{ width: 280 }}>
              <Select
                showSearch optionFilterProp="label"
                disabled={!!editingOrder}
                options={contractSkus.length
                  ? contractSkus.map((line: any) => ({
                    value: line.sku,
                    label: `${line.sku_code} ${line.sku_name}`,
                  }))
                  : skuOptions}
              />
            </Form.Item>
            <Form.Item name="warehouse_id" label="提货仓库" rules={[{ required: true }]} style={{ width: 240 }}>
              <Select showSearch optionFilterProp="label" options={warehouseOptions} />
            </Form.Item>
            <Form.Item name="plan_id" label="提货计划" style={{ width: 240 }}>
              <Select
                allowClear
                options={contractPlans.map((p: any) => ({
                  value: p.id, label: `${p.period} ${p.status_display || ''}`,
                }))}
              />
            </Form.Item>
            <Form.Item name="planned_qty" label="计划数量" rules={[{ required: true }]} style={{ width: 140 }}>
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="uom_id" label="计量单位" style={{ width: 140 }}>
              <Select allowClear showSearch optionFilterProp="label" options={uomOptions} />
            </Form.Item>
            <Form.Item name="doc_date" label="单据日期" style={{ width: 150 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="transport_mode" label="运输方式" style={{ width: 140 }}>
              <Select options={(meta.delivery_modes || []).map((t: any) => ({
                value: t.value, label: t.label,
              }))} />
            </Form.Item>
            <Form.Item name="load_place" label="装货地" style={{ width: 180 }}>
              <Input />
            </Form.Item>
            <Form.Item name="unload_place" label="卸货地" style={{ width: 180 }}>
              <Input />
            </Form.Item>
            <Form.Item name="note" label="备注" style={{ width: 320 }}>
              <Input />
            </Form.Item>
          </Space>
        </Form>
      </Modal>

      <Modal
        title={editingPlan ? '编辑提货计划' : '新建提货计划'}
        open={planOpen}
        onCancel={() => setPlanOpen(false)}
        onOk={submitPlan}
        okText="保存"
        destroyOnClose
      >
        <Form form={planForm} layout="vertical">
          <Form.Item name="contract_id" label="合同" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={contractOptions}
              disabled={!!editingPlan}
            />
          </Form.Item>
          <Form.Item name="period" label="计划期" rules={[{ required: true }]}>
            <Input placeholder="如 2026-11 / 2026-Q4" />
          </Form.Item>
          <Form.Item name="planned_qty" label="计划数量" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="planned_date" label="计划日期" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title="进场过磅（毛重）"
        open={weighInOpen}
        onCancel={() => setWeighInOpen(false)}
        onOk={submitWeighIn}
        okText="录入"
        destroyOnClose
      >
        <Form form={weighInForm} layout="vertical">
          <Form.Item name="gross_weight" label="毛重" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="device_id" label="地磅设备">
            <Select allowClear options={deviceOptions} placeholder="不选则记为人工录入" />
          </Form.Item>
          <Form.Item name="plate_no" label="车牌号">
            <Input placeholder="留空则取派车单车牌" />
          </Form.Item>
          <Form.Item name="ticket_no" label="磅单号">
            <Input placeholder="留空自动生成" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="出场过磅（皮重）"
        open={weighOutOpen}
        onCancel={() => setWeighOutOpen(false)}
        onOk={submitWeighOut}
        okText="录入"
        destroyOnClose
      >
        <Form form={weighOutForm} layout="vertical">
          <Form.Item name="tare_weight" label="皮重" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="创建派车单"
        open={transportOpen}
        onCancel={() => setTransportOpen(false)}
        onOk={submitTransport}
        okText="创建"
        destroyOnClose
      >
        <Form form={transportForm} layout="vertical">
          <Form.Item name="carrier_id" label="承运商" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={carrierOptions}
              onChange={(value) => {
                setTransportCarrier(value);
                transportForm.setFieldsValue({ vehicle_id: undefined, driver_id: undefined });
              }}
            />
          </Form.Item>
          <Form.Item name="vehicle_id" label="车辆" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={carrierVehicles.map((v: any) => ({
                value: v.id, label: `${v.plate_no} ${v.vehicle_type || ''}`,
              }))}
              placeholder={transportCarrier ? '选择车辆' : '请先选择承运商'}
            />
          </Form.Item>
          <Form.Item name="driver_id" label="司机" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={carrierDrivers.map((d: any) => ({
                value: d.id, label: `${d.name} ${d.phone || ''}`,
              }))}
              placeholder={transportCarrier ? '选择司机' : '请先选择承运商'}
            />
          </Form.Item>
          <Space>
            <Form.Item name="freight_rate" label="运费单价">
              <InputNumber min={0} precision={6} style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="freight_bearer" label="运费承担">
              <Select
                allowClear
                style={{ width: 160 }}
                options={(meta.freight_bearers || []).map((t: any) => ({
                  value: t.value, label: t.label,
                }))}
              />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default DeliveryManagement;