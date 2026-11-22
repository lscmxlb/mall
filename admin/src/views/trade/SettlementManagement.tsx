// M6-3 结算管理：大宗结算单（实提量/质量奖罚/运费扣减/开票应收）与运费结算
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, EyeOutlined, PlusOutlined, ReloadOutlined, SendOutlined,
  StopOutlined,
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const SETTLEMENT_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  confirmed: { label: '已确认', color: 'processing' },
  invoiced: { label: '已开票', color: 'blue' },
  received: { label: '已收款', color: 'green' },
  closed: { label: '已关闭', color: 'default' },
  voided: { label: '已作废', color: 'red' },
};

const FREIGHT_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  confirmed: { label: '已确认', color: 'processing' },
  paid: { label: '已支付', color: 'green' },
  voided: { label: '已作废', color: 'red' },
};

const ADJUSTMENT_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  confirmed: { label: '已确认', color: 'processing' },
  invoiced: { label: '已开票', color: 'blue' },
  closed: { label: '已关闭', color: 'default' },
  voided: { label: '已作废', color: 'red' },
};

const fmt = (value?: Dayjs | null) => (value ? value.format('YYYY-MM-DD') : null);
const tag = (map: Record<string, { label: string; color: string }>, value: string, display?: string) => (
  <Tag color={map[value]?.color || 'default'}>{display || map[value]?.label || value || '-'}</Tag>
);

const SettlementManagement: React.FC<{ defaultTab?: string }> = ({ defaultTab = 'settlements' }) => {
  const [meta, setMeta] = useState<any>({});
  const [contracts, setContracts] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState(defaultTab);

  const [settlements, setSettlements] = useState<any[]>([]);
  const [settlementCount, setSettlementCount] = useState(0);
  const [settlementPage, setSettlementPage] = useState(1);
  const [settlementLoading, setSettlementLoading] = useState(false);
  const [settlementFilter, setSettlementFilter] = useState<Record<string, any>>({});
  const [settlementKeyword, setSettlementKeyword] = useState('');

  const [freights, setFreights] = useState<any[]>([]);
  const [freightCount, setFreightCount] = useState(0);
  const [freightPage, setFreightPage] = useState(1);
  const [freightLoading, setFreightLoading] = useState(false);
  const [freightFilter, setFreightFilter] = useState<Record<string, any>>({});
  const [freightKeyword, setFreightKeyword] = useState('');

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [freightDetailOpen, setFreightDetailOpen] = useState(false);
  const [freightDetail, setFreightDetail] = useState<any>(null);

  const [settlementOpen, setSettlementOpen] = useState(false);
  const [settlementForm] = Form.useForm();
  const [eligibleOrders, setEligibleOrders] = useState<any[]>([]);

  const [freightOpen, setFreightOpen] = useState(false);
  const [freightForm] = Form.useForm();
  const [eligibleTransports, setEligibleTransports] = useState<any[]>([]);

  const [invoiceOpen, setInvoiceOpen] = useState(false);
  const [invoiceForm] = Form.useForm();

  const [adjustments, setAdjustments] = useState<any[]>([]);
  const [adjustmentCount, setAdjustmentCount] = useState(0);
  const [adjustmentPage, setAdjustmentPage] = useState(1);
  const [adjustmentLoading, setAdjustmentLoading] = useState(false);
  const [adjustmentFilter, setAdjustmentFilter] = useState<Record<string, any>>({});
  const [adjustmentKeyword, setAdjustmentKeyword] = useState('');
  const [adjustmentDetailOpen, setAdjustmentDetailOpen] = useState(false);
  const [adjustmentDetail, setAdjustmentDetail] = useState<any>(null);
  const [adjustmentOpen, setAdjustmentOpen] = useState(false);
  const [adjustmentForm] = Form.useForm();
  const [eligibleSettlements, setEligibleSettlements] = useState<any[]>([]);

  const contractOptions = useMemo(
    () => contracts.map((c: any) => ({
      value: c.id, label: `${c.doc_no} ${c.partner_name || ''}`,
    })),
    [contracts],
  );
  const carrierOptions = useMemo(
    () => (meta.carriers || []).map((c: any) => ({
      value: c.id, label: `${c.code || ''} ${c.name}`,
    })),
    [meta],
  );

  const loadBase = async () => {
    try {
      const [metaRes, contractRes] = await Promise.all([
        tradeApi.meta(),
        tradeApi.contracts({ page_size: 200, status: 'active,executing,completed' }),
      ]);
      setMeta(metaRes.data || {});
      setContracts(contractRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const loadSettlements = async (p = 1, f = settlementFilter, q = settlementKeyword) => {
    setSettlementLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.settlements(params);
      setSettlements(res.data?.results || []);
      setSettlementCount(res.data?.count || 0);
      setSettlementPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载结算单失败');
    } finally {
      setSettlementLoading(false);
    }
  };

  const loadFreights = async (p = 1, f = freightFilter, q = freightKeyword) => {
    setFreightLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.freightSettlements(params);
      setFreights(res.data?.results || []);
      setFreightCount(res.data?.count || 0);
      setFreightPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载运费结算失败');
    } finally {
      setFreightLoading(false);
    }
  };

  const loadAdjustments = async (p = 1, f = adjustmentFilter, q = adjustmentKeyword) => {
    setAdjustmentLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.priceAdjustments(params);
      setAdjustments(res.data?.results || []);
      setAdjustmentCount(res.data?.count || 0);
      setAdjustmentPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载价格补差失败');
    } finally {
      setAdjustmentLoading(false);
    }
  };

  useEffect(() => {
    loadBase();
    loadSettlements(1);
    loadFreights(1);
    loadAdjustments(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    setActiveTab(defaultTab);
  }, [defaultTab]);

  const openSettlementCreate = () => {
    settlementForm.resetFields();
    setEligibleOrders([]);
    settlementForm.setFieldsValue({ doc_date: dayjs(), other_adjust: 0 });
    setSettlementOpen(true);
  };

  const onSettlementContractChange = async (contractId: number) => {
    settlementForm.setFieldsValue({ delivery_order_ids: undefined });
    setEligibleOrders([]);
    if (!contractId) return;
    try {
      const res = await tradeApi.deliveryOrders({
        contract_id: contractId, page_size: 200, status: 'signed,settled,closed',
      });
      setEligibleOrders(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载可结算提货单失败');
    }
  };

  const submitSettlement = async () => {
    const values = await settlementForm.validateFields();
    try {
      const res = await tradeApi.createSettlement({
        contract_id: values.contract_id,
        delivery_order_ids: values.delivery_order_ids,
        period: values.period || '',
        doc_date: fmt(values.doc_date),
        other_adjust: values.other_adjust ?? 0,
        note: values.note || '',
      });
      message.success('结算单已创建');
      setSettlementOpen(false);
      loadSettlements(1);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    try {
      const res = await tradeApi.settlement(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const settlementAction = async (action: string, label: string) => {
    if (!detail) return;
    try {
      const res = await tradeApi.settlementAction(detail.id, action);
      setDetail(res.data);
      message.success(`${label}成功`);
      loadSettlements(settlementPage);
      loadBase();
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openFreightCreate = () => {
    freightForm.resetFields();
    setEligibleTransports([]);
    freightForm.setFieldsValue({ doc_date: dayjs(), tax_rate: 9, is_tax_inclusive: true });
    setFreightOpen(true);
  };

  const onFreightCarrierChange = async (carrierId: number) => {
    freightForm.setFieldsValue({ transport_order_ids: undefined });
    setEligibleTransports([]);
    if (!carrierId) return;
    try {
      const res = await tradeApi.transportOrders({
        carrier_id: carrierId, page_size: 200, status: 'delivered',
      });
      setEligibleTransports(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载可结算派车单失败');
    }
  };

  const submitFreight = async () => {
    const values = await freightForm.validateFields();
    try {
      const res = await tradeApi.createFreightSettlement({
        carrier_id: values.carrier_id,
        transport_order_ids: values.transport_order_ids,
        period: values.period || '',
        doc_date: fmt(values.doc_date),
        tax_rate: values.tax_rate,
        is_tax_inclusive: values.is_tax_inclusive,
        note: values.note || '',
      });
      message.success('运费结算已创建');
      setFreightOpen(false);
      loadFreights(1);
      setFreightDetail(res.data);
      setFreightDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const openFreightDetail = async (record: any) => {
    setFreightDetailOpen(true);
    setFreightDetail(null);
    try {
      const res = await tradeApi.freightSettlement(record.id);
      setFreightDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const freightAction = async (action: string, label: string) => {
    if (!freightDetail) return;
    try {
      const res = await tradeApi.freightSettlementAction(freightDetail.id, action);
      setFreightDetail(res.data);
      message.success(`${label}成功`);
      loadFreights(freightPage);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openFreightInvoice = () => {
    invoiceForm.resetFields();
    invoiceForm.setFieldsValue({
      invoice_no: freightDetail?.carrier_invoice_no || '',
      invoice_received_at: freightDetail?.invoice_received_at
        ? dayjs(freightDetail.invoice_received_at) : dayjs(),
    });
    setInvoiceOpen(true);
  };

  const submitFreightInvoice = async () => {
    if (!freightDetail) return;
    const values = await invoiceForm.validateFields();
    try {
      const res = await tradeApi.freightSettlementAction(freightDetail.id, 'invoice', {
        invoice_no: values.invoice_no,
        invoice_received_at: values.invoice_received_at
          ? values.invoice_received_at.toISOString() : null,
      });
      setFreightDetail(res.data);
      setInvoiceOpen(false);
      message.success('承运商发票已登记');
      loadFreights(freightPage);
    } catch (e: any) {
      message.error(e?.message || '登记发票失败');
    }
  };

  const openAdjustmentCreate = async () => {
    adjustmentForm.resetFields();
    adjustmentForm.setFieldsValue({ doc_date: dayjs() });
    setEligibleSettlements([]);
    setAdjustmentOpen(true);
    try {
      const res = await tradeApi.settlements({
        page_size: 200, status: 'invoiced,received,closed',
      });
      setEligibleSettlements(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载可补差结算单失败');
    }
  };

  const submitAdjustment = async () => {
    const values = await adjustmentForm.validateFields();
    try {
      const res = await tradeApi.createPriceAdjustment({
        settlement_id: values.settlement_id,
        doc_date: fmt(values.doc_date),
        note: values.note || '',
      });
      message.success('价格补差单已生成');
      setAdjustmentOpen(false);
      loadAdjustments(1);
      setAdjustmentDetail(res.data);
      setAdjustmentDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '生成补差单失败');
    }
  };

  const openAdjustmentDetail = async (record: any) => {
    setAdjustmentDetailOpen(true);
    setAdjustmentDetail(null);
    try {
      const res = await tradeApi.priceAdjustment(record.id);
      setAdjustmentDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载补差详情失败');
    }
  };

  const adjustmentAction = async (action: string, label: string) => {
    if (!adjustmentDetail) return;
    try {
      const res = await tradeApi.priceAdjustmentAction(adjustmentDetail.id, action);
      setAdjustmentDetail(res.data);
      message.success(`${label}成功`);
      loadAdjustments(adjustmentPage);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const settlementColumns = [
    { title: '结算单号', dataIndex: 'doc_no', width: 160 },
    { title: '单据日期', dataIndex: 'doc_date', width: 120 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '客户', dataIndex: 'partner_name', width: 160, ellipsis: true },
    { title: '结算期', dataIndex: 'period', width: 100 },
    {
      title: '结算数量', dataIndex: 'qty', width: 130, align: 'right' as const,
      render: (v: string, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    {
      title: '货款', dataIndex: 'amount', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '质量调整', dataIndex: 'quality_adjust', width: 120, align: 'right' as const,
      render: (v: string) => (
        <span style={{ color: Number(v) < 0 ? '#cf1322' : Number(v) > 0 ? '#3f8600' : undefined }}>
          {money(v)}
        </span>
      ),
    },
    {
      title: '运费调整', dataIndex: 'freight_adjust', width: 120, align: 'right' as const,
      render: (v: string) => (
        <span style={{ color: Number(v) < 0 ? '#cf1322' : Number(v) > 0 ? '#3f8600' : undefined }}>
          {money(v)}
        </span>
      ),
    },
    {
      title: '其他调整', dataIndex: 'other_adjust', width: 110, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '最终金额', dataIndex: 'final_amount', width: 140, align: 'right' as const,
      render: (v: string) => <strong>{money(v)}</strong>,
    },
    {
      title: '超差', dataIndex: 'over_tolerance', width: 80,
      render: (v: boolean) => (v ? <Tag color="red">超差</Tag> : '-'),
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(SETTLEMENT_STATUS, v, row.status_display),
    },
    { title: '发票', dataIndex: 'invoice_no', width: 150, ellipsis: true },
    {
      title: '操作', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(row)}>详情</Button>
      ),
    },
  ];

  const freightColumns = [
    { title: '运费结算号', dataIndex: 'doc_no', width: 160 },
    { title: '单据日期', dataIndex: 'doc_date', width: 120 },
    { title: '承运商', dataIndex: 'carrier_name', width: 180, ellipsis: true },
    { title: '结算期', dataIndex: 'period', width: 100 },
    {
      title: '运费（含税）', dataIndex: 'amount', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '税额', dataIndex: 'tax_amount', width: 110, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(FREIGHT_STATUS, v, row.status_display),
    },
    { title: '运费凭证', dataIndex: 'journal_no', width: 150, ellipsis: true },
    { title: '应付单', dataIndex: 'payable_code', width: 150, ellipsis: true },
    { title: '承运商发票', dataIndex: 'carrier_invoice_no', width: 150, ellipsis: true },
    {
      title: '操作', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button size="small" icon={<EyeOutlined />} onClick={() => openFreightDetail(row)}>详情</Button>
      ),
    },
  ];

  const adjustmentColumns = [
    { title: '补差单号', dataIndex: 'doc_no', width: 160 },
    { title: '单据日期', dataIndex: 'doc_date', width: 120 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '客户', dataIndex: 'partner_name', width: 160, ellipsis: true },
    { title: '结算期', dataIndex: 'period', width: 100 },
    { title: '原结算单', dataIndex: 'settlement_no', width: 160 },
    {
      title: '补差数量', dataIndex: 'qty', width: 130, align: 'right' as const,
      render: (v: string, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    {
      title: '暂定均价', dataIndex: 'provisional_price', width: 110,
      align: 'right' as const, render: (v: string) => money(v),
    },
    {
      title: '最终均价', dataIndex: 'final_price', width: 110,
      align: 'right' as const, render: (v: string) => money(v),
    },
    {
      title: '补差金额', dataIndex: 'amount', width: 140, align: 'right' as const,
      render: (v: string) => (
        <strong style={{ color: Number(v) < 0 ? '#cf1322' : '#3f8600' }}>{money(v)}</strong>
      ),
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(ADJUSTMENT_STATUS, v, row.status_display),
    },
    { title: '发票', dataIndex: 'invoice_no', width: 150, ellipsis: true },
    {
      title: '操作', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button size="small" icon={<EyeOutlined />} onClick={() => openAdjustmentDetail(row)}>详情</Button>
      ),
    },
  ];

  const adjustmentsTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear placeholder="补差单/合同/结算单/客户" style={{ width: 260 }}
          value={adjustmentKeyword}
          onChange={(e) => setAdjustmentKeyword(e.target.value)}
          onSearch={() => loadAdjustments(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 130 }}
          options={Object.entries(ADJUSTMENT_STATUS).map(
            ([value, v]) => ({ value, label: v.label }),
          )}
          onChange={(value) => {
            const next = { ...adjustmentFilter, status: value };
            setAdjustmentFilter(next);
            loadAdjustments(1, next);
          }}
        />
        <Select
          allowClear showSearch optionFilterProp="label" placeholder="合同"
          style={{ width: 220 }}
          options={contractOptions}
          onChange={(value) => {
            const next = { ...adjustmentFilter, contract_id: value };
            setAdjustmentFilter(next);
            loadAdjustments(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadAdjustments(adjustmentPage)}>刷新</Button>
        <Permission required="trade:adjustment:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openAdjustmentCreate}>
            生成补差单
          </Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={adjustmentLoading}
        columns={adjustmentColumns}
        dataSource={adjustments}
        scroll={{ x: 1800 }}
        pagination={{
          current: adjustmentPage, total: adjustmentCount, pageSize: 20,
          showTotal: (t) => `共 ${t} 条`, onChange: (p) => loadAdjustments(p),
        }}
      />
    </>
  );

  const settlementsTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear placeholder="结算单/合同/客户" style={{ width: 240 }}
          value={settlementKeyword}
          onChange={(e) => setSettlementKeyword(e.target.value)}
          onSearch={() => loadSettlements(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 130 }}
          options={Object.entries(SETTLEMENT_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...settlementFilter, status: value };
            setSettlementFilter(next);
            loadSettlements(1, next);
          }}
        />
        <Select
          allowClear showSearch optionFilterProp="label" placeholder="合同"
          style={{ width: 220 }}
          options={contractOptions}
          onChange={(value) => {
            const next = { ...settlementFilter, contract_id: value };
            setSettlementFilter(next);
            loadSettlements(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadSettlements(settlementPage)}>刷新</Button>
        <Permission required="trade:settlement:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openSettlementCreate}>新建结算单</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={settlementLoading}
        columns={settlementColumns}
        dataSource={settlements}
        scroll={{ x: 1900 }}
        pagination={{
          current: settlementPage, total: settlementCount, pageSize: 20,
          showTotal: (t) => `共 ${t} 条`, onChange: (p) => loadSettlements(p),
        }}
      />
    </>
  );

  const freightsTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear placeholder="运费结算号/承运商" style={{ width: 240 }}
          value={freightKeyword}
          onChange={(e) => setFreightKeyword(e.target.value)}
          onSearch={() => loadFreights(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 130 }}
          options={Object.entries(FREIGHT_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...freightFilter, status: value };
            setFreightFilter(next);
            loadFreights(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadFreights(freightPage)}>刷新</Button>
        <Permission required="trade:freight:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openFreightCreate}>新建运费结算</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={freightLoading}
        columns={freightColumns}
        dataSource={freights}
        scroll={{ x: 1200 }}
        pagination={{
          current: freightPage, total: freightCount, pageSize: 20,
          showTotal: (t) => `共 ${t} 条`, onChange: (p) => loadFreights(p),
        }}
      />
    </>
  );

  const detailActions = detail ? (
    <Space style={{ marginBottom: 12 }} wrap>
      {detail.status === 'draft' && (
        <Permission required="trade:settlement:confirm">
          <Button type="primary" icon={<CheckCircleOutlined />}
            onClick={() => settlementAction('confirm', '确认')}>确认结算</Button>
        </Permission>
      )}
      {detail.status === 'confirmed' && (
        <Permission required="trade:settlement:invoice">
          <Button type="primary" icon={<SendOutlined />}
            onClick={() => settlementAction('invoice', '开票')}>开票并生成应收</Button>
        </Permission>
      )}
      {detail.status === 'invoiced' && (
        <Permission required="trade:settlement:close">
          <Button type="primary" icon={<CheckCircleOutlined />}
            onClick={() => settlementAction('receive', '登记收款')}>登记收款</Button>
        </Permission>
      )}
      {['invoiced', 'received'].includes(detail.status) && (
        <Permission required="trade:settlement:close">
          <Button onClick={() => settlementAction('close', '关闭')}>关闭结算</Button>
        </Permission>
      )}
      {['draft', 'confirmed'].includes(detail.status) && (
        <Permission required="trade:settlement:void">
          <Popconfirm title="作废后不可恢复，确认？" onConfirm={() => settlementAction('void', '作废')}>
            <Button danger icon={<StopOutlined />}>作废</Button>
          </Popconfirm>
        </Permission>
      )}
      <Button icon={<ReloadOutlined />} onClick={() => detail && openDetail(detail)}>刷新</Button>
    </Space>
  ) : null;

  const freightActions = freightDetail ? (
    <Space style={{ marginBottom: 12 }} wrap>
      {freightDetail.status === 'draft' && (
        <Permission required="trade:freight:manage">
          <Button type="primary" icon={<CheckCircleOutlined />}
            onClick={() => freightAction('confirm', '确认')}>确认并生成应付</Button>
        </Permission>
      )}
      {freightDetail.status === 'confirmed' && (
        <Permission required="trade:freight:manage">
          <Button type="primary" icon={<CheckCircleOutlined />}
            onClick={() => freightAction('pay', '登记支付')}>登记支付</Button>
        </Permission>
      )}
      {['confirmed', 'paid'].includes(freightDetail.status) && (
        <Permission required="trade:freight:manage">
          <Button icon={<SendOutlined />} onClick={openFreightInvoice}>
            {freightDetail.carrier_invoice_no ? '更新承运商发票' : '登记承运商发票'}
          </Button>
        </Permission>
      )}
      {['draft', 'confirmed'].includes(freightDetail.status) && (
        <Permission required="trade:freight:manage">
          <Popconfirm title="作废后不可恢复，确认？" onConfirm={() => freightAction('void', '作废')}>
            <Button danger icon={<StopOutlined />}>作废</Button>
          </Popconfirm>
        </Permission>
      )}
    </Space>
  ) : null;

  const adjustmentActions = adjustmentDetail ? (
    <Space style={{ marginBottom: 12 }} wrap>
      {adjustmentDetail.status === 'draft' && (
        <Permission required="trade:adjustment:manage">
          <Button type="primary" icon={<CheckCircleOutlined />}
            onClick={() => adjustmentAction('confirm', '确认')}>确认补差</Button>
        </Permission>
      )}
      {adjustmentDetail.status === 'confirmed' && (
        <Permission required="trade:adjustment:manage">
          <Button type="primary" icon={<SendOutlined />}
            onClick={() => adjustmentAction('invoice', '开票')}>
            差额开票（负差红字）
          </Button>
        </Permission>
      )}
      {adjustmentDetail.status === 'invoiced' && (
        <Permission required="trade:adjustment:manage">
          <Button icon={<CheckCircleOutlined />}
            onClick={() => adjustmentAction('close', '关闭')}>关闭补差</Button>
        </Permission>
      )}
      {['draft', 'confirmed'].includes(adjustmentDetail.status) && (
        <Permission required="trade:adjustment:manage">
          <Popconfirm title="作废后不可恢复，确认？" onConfirm={() => adjustmentAction('void', '作废')}>
            <Button danger icon={<StopOutlined />}>作废</Button>
          </Popconfirm>
        </Permission>
      )}
      <Button icon={<ReloadOutlined />}
        onClick={() => adjustmentDetail && openAdjustmentDetail(adjustmentDetail)}>刷新</Button>
    </Space>
  ) : null;

  return (
    <div>
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          { key: 'settlements', label: '结算单', children: settlementsTab },
          { key: 'freights', label: '运费结算', children: freightsTab },
          { key: 'adjustments', label: '价格补差', children: adjustmentsTab },
        ]}
      />

      <Drawer
        title={detail ? `结算单 ${detail.doc_no}` : '结算单详情'}
        open={detailOpen}
        width={1000}
        onClose={() => setDetailOpen(false)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="合同">{detail.contract_no}</Descriptions.Item>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="状态">
                {tag(SETTLEMENT_STATUS, detail.status, detail.status_display)}
              </Descriptions.Item>
              <Descriptions.Item label="结算期">{detail.period || '-'}</Descriptions.Item>
              <Descriptions.Item label="单据日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="币种">{detail.currency_code}</Descriptions.Item>
              <Descriptions.Item label="结算数量">
                {money(detail.qty)} {detail.uom_symbol}
              </Descriptions.Item>
              <Descriptions.Item label="平均单价">{money(detail.avg_price)}</Descriptions.Item>
              <Descriptions.Item label="货款">{money(detail.amount)}</Descriptions.Item>
              <Descriptions.Item label="质量调整">{money(detail.quality_adjust)}</Descriptions.Item>
              <Descriptions.Item label="运费调整">{money(detail.freight_adjust)}</Descriptions.Item>
              <Descriptions.Item label="其他调整">{money(detail.other_adjust)}</Descriptions.Item>
              <Descriptions.Item label="最终金额"><strong>{money(detail.final_amount)}</strong></Descriptions.Item>
              <Descriptions.Item label="超差">{detail.over_tolerance ? '是' : '否'}</Descriptions.Item>
              <Descriptions.Item label="发票">{detail.invoice_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={3}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>
            {detailActions}
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.lines || []}
              columns={[
                { title: '行号', dataIndex: 'line_no', width: 70 },
                { title: '提货单', dataIndex: 'delivery_doc_no', width: 150 },
                { title: '磅单', dataIndex: 'ticket_no', width: 140 },
                { title: '物料', dataIndex: 'sku_code', width: 120 },
                {
                  title: '数量', dataIndex: 'qty', width: 130, align: 'right' as const,
                  render: (v: string, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
                },
                { title: '单价', dataIndex: 'price', width: 110, align: 'right' as const, render: (v: string) => money(v) },
                { title: '货款', dataIndex: 'amount', width: 130, align: 'right' as const, render: (v: string) => money(v) },
                {
                  title: '质量调整', dataIndex: 'quality_adjust', width: 120, align: 'right' as const,
                  render: (v: string) => money(v),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Drawer
        title={freightDetail ? `运费结算 ${freightDetail.doc_no}` : '运费结算详情'}
        open={freightDetailOpen}
        width={900}
        onClose={() => setFreightDetailOpen(false)}
      >
        {freightDetail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="承运商">{freightDetail.carrier_name}</Descriptions.Item>
              <Descriptions.Item label="状态">
                {tag(FREIGHT_STATUS, freightDetail.status, freightDetail.status_display)}
              </Descriptions.Item>
              <Descriptions.Item label="结算期">{freightDetail.period || '-'}</Descriptions.Item>
              <Descriptions.Item label="单据日期">{freightDetail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="运费（含税）">{money(freightDetail.amount)}</Descriptions.Item>
              <Descriptions.Item label="不含税运费">{money(freightDetail.net_amount)}</Descriptions.Item>
              <Descriptions.Item label="进项税额">{money(freightDetail.tax_amount)}</Descriptions.Item>
              <Descriptions.Item label="税率">
                {freightDetail.tax_rate == null ? '-' : `${Number(freightDetail.tax_rate)}%`}
                {freightDetail.is_tax_inclusive ? '（含税）' : '（不含税）'}
              </Descriptions.Item>
              <Descriptions.Item label="折算汇率">{freightDetail.conversion_rate ?? '-'}</Descriptions.Item>
              <Descriptions.Item label="运费凭证">
                {freightDetail.journal_no || '-'}
                {freightDetail.journal_doc_status ? `（${freightDetail.journal_doc_status}）` : ''}
              </Descriptions.Item>
              <Descriptions.Item label="应付单">{freightDetail.payable_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="承运商发票">{freightDetail.carrier_invoice_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="收票时间">
                {freightDetail.invoice_received_at
                  ? dayjs(freightDetail.invoice_received_at).format('YYYY-MM-DD HH:mm') : '-'}
              </Descriptions.Item>
              <Descriptions.Item label="备注" span={3}>{freightDetail.note || '-'}</Descriptions.Item>
            </Descriptions>
            {freightActions}
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={(freightDetail.transport_orders || []).map(
                (id: number, index: number) => ({
                  id,
                  doc_no: (freightDetail.transport_order_nos || [])[index] || id,
                }),
              )}
              columns={[{ title: '派车单号', dataIndex: 'doc_no', width: 180 }]}
            />
          </>
        )}
      </Drawer>

      <Drawer
        title={adjustmentDetail ? `价格补差 ${adjustmentDetail.doc_no}` : '价格补差详情'}
        open={adjustmentDetailOpen}
        width={1000}
        onClose={() => setAdjustmentDetailOpen(false)}
      >
        {adjustmentDetail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 12 }}>
              <Descriptions.Item label="合同">{adjustmentDetail.contract_no}</Descriptions.Item>
              <Descriptions.Item label="客户">{adjustmentDetail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="状态">
                {tag(ADJUSTMENT_STATUS, adjustmentDetail.status, adjustmentDetail.status_display)}
              </Descriptions.Item>
              <Descriptions.Item label="原结算单">
                {adjustmentDetail.settlement_no || '-'}
              </Descriptions.Item>
              <Descriptions.Item label="单据日期">{adjustmentDetail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="结算期">{adjustmentDetail.period || '-'}</Descriptions.Item>
              <Descriptions.Item label="采样窗口" span={2}>
                {(adjustmentDetail.window_start || '-')} ~ {(adjustmentDetail.window_end || '-')}
              </Descriptions.Item>
              <Descriptions.Item label="基准价指数">
                {adjustmentDetail.index_code || '-'}
              </Descriptions.Item>
              <Descriptions.Item label="补差数量">
                {money(adjustmentDetail.qty)} {adjustmentDetail.uom_symbol}
              </Descriptions.Item>
              <Descriptions.Item label="暂定均价">
                {money(adjustmentDetail.provisional_price)}
              </Descriptions.Item>
              <Descriptions.Item label="最终均价">
                {money(adjustmentDetail.final_price)}
              </Descriptions.Item>
              <Descriptions.Item label="补差金额">
                <strong style={{
                  color: Number(adjustmentDetail.amount) < 0 ? '#cf1322' : '#3f8600',
                }}>
                  {money(adjustmentDetail.amount)}
                </strong>
              </Descriptions.Item>
              <Descriptions.Item label="差额发票">
                {adjustmentDetail.invoice_no || '-'}
              </Descriptions.Item>
              <Descriptions.Item label="币种">{adjustmentDetail.currency_code}</Descriptions.Item>
              <Descriptions.Item label="备注" span={3}>
                {adjustmentDetail.note || '-'}
              </Descriptions.Item>
            </Descriptions>
            {adjustmentActions}
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={adjustmentDetail.lines || []}
              columns={[
                { title: '行号', dataIndex: 'line_no', width: 60 },
                { title: '提货单', dataIndex: 'delivery_doc_no', width: 150 },
                { title: '物料', dataIndex: 'sku_code', width: 110 },
                {
                  title: '数量', dataIndex: 'qty', width: 120, align: 'right' as const,
                  render: (v: string, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
                },
                {
                  title: '暂定价', dataIndex: 'provisional_price', width: 100,
                  align: 'right' as const, render: (v: string) => money(v),
                },
                {
                  title: '终价', dataIndex: 'final_price', width: 100,
                  align: 'right' as const, render: (v: string) => money(v),
                },
                {
                  title: '差价金额', dataIndex: 'price_amount', width: 120,
                  align: 'right' as const, render: (v: string) => money(v),
                },
                {
                  title: '质量差额', dataIndex: 'quality_delta', width: 120,
                  align: 'right' as const, render: (v: string) => money(v),
                },
                {
                  title: '补差金额', dataIndex: 'amount', width: 130,
                  align: 'right' as const,
                  render: (v: string) => (
                    <strong style={{ color: Number(v) < 0 ? '#cf1322' : '#3f8600' }}>
                      {money(v)}
                    </strong>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="新建结算单"
        open={settlementOpen}
        width={720}
        onCancel={() => setSettlementOpen(false)}
        onOk={submitSettlement}
        destroyOnClose
      >
        <Form form={settlementForm} layout="vertical">
          <Form.Item name="contract_id" label="合同" rules={[{ required: true, message: '请选择合同' }]}>
            <Select
              showSearch optionFilterProp="label" options={contractOptions}
              onChange={onSettlementContractChange}
            />
          </Form.Item>
          <Form.Item
            name="delivery_order_ids" label="可结算提货单（已签收/已结算）"
            rules={[{ required: true, message: '请选择提货单' }]}
          >
            <Select
              mode="multiple" optionFilterProp="label"
              options={eligibleOrders.map((o: any) => ({
                value: o.id,
                label: `${o.doc_no} ${money(o.actual_qty || 0)}${o.uom_symbol || ''}`,
              }))}
              placeholder="先选择合同"
            />
          </Form.Item>
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="period" label="结算期" style={{ flex: 1 }}>
              <Input placeholder="留空按单据月份，如 2026-11" maxLength={16} />
            </Form.Item>
            <Form.Item name="doc_date" label="单据日期" style={{ flex: 1 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="other_adjust" label="其他调整（正加/负减）" style={{ flex: 1 }}>
              <InputNumber style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新建运费结算"
        open={freightOpen}
        width={720}
        onCancel={() => setFreightOpen(false)}
        onOk={submitFreight}
        destroyOnClose
      >
        <Form form={freightForm} layout="vertical">
          <Form.Item name="carrier_id" label="承运商" rules={[{ required: true, message: '请选择承运商' }]}>
            <Select
              showSearch optionFilterProp="label" options={carrierOptions}
              onChange={onFreightCarrierChange}
            />
          </Form.Item>
          <Form.Item
            name="transport_order_ids" label="可结算派车单（已送达）"
            rules={[{ required: true, message: '请选择派车单' }]}
          >
            <Select
              mode="multiple" optionFilterProp="label"
              options={eligibleTransports.map((t: any) => ({
                value: t.id,
                label: `${t.doc_no} ${t.delivery_doc_no || ''} ${t.plate_no || ''} 运费 ${money(t.freight_amount)}`,
              }))}
              placeholder="先选择承运商"
            />
          </Form.Item>
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item name="period" label="结算期" style={{ flex: 1 }}>
              <Input placeholder="留空按单据月份，如 2026-11" maxLength={16} />
            </Form.Item>
            <Form.Item name="doc_date" label="单据日期" style={{ flex: 1 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Space size={12} style={{ display: 'flex' }}>
            <Form.Item
              name="tax_rate" label="运输税率（%）" style={{ flex: 1 }}
              extra="确认时按税率拆分不含税运费与进项税额"
            >
              <InputNumber style={{ width: '100%' }} min={0} max={100} step={0.5} />
            </Form.Item>
            <Form.Item
              name="is_tax_inclusive" label="计价口径" style={{ flex: 1 }}
              extra="含税：派车单运费即为含税金额"
            >
              <Select
                options={[
                  { value: true, label: '含税价（默认）' },
                  { value: false, label: '不含税价（另加税额）' },
                ]}
              />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={freightDetail ? `登记承运商发票 ${freightDetail.doc_no}` : '登记承运商发票'}
        open={invoiceOpen}
        width={520}
        onCancel={() => setInvoiceOpen(false)}
        onOk={submitFreightInvoice}
        destroyOnClose
      >
        <Form form={invoiceForm} layout="vertical">
          <Form.Item
            name="invoice_no" label="承运商发票号"
            rules={[{ required: true, message: '请填写承运商发票号' }]}
          >
            <Input maxLength={64} placeholder="承运商单独开具的运输发票号" />
          </Form.Item>
          <Form.Item name="invoice_received_at" label="收票时间">
            <DatePicker showTime style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="生成价格补差单"
        open={adjustmentOpen}
        width={720}
        onCancel={() => setAdjustmentOpen(false)}
        onOk={submitAdjustment}
        destroyOnClose
      >
        <Form form={adjustmentForm} layout="vertical">
          <Form.Item
            name="settlement_id" label="原结算单（已开票/已收款/已关闭，且含暂定价行）"
            rules={[{ required: true, message: '请选择结算单' }]}
          >
            <Select
              showSearch optionFilterProp="label"
              options={eligibleSettlements.map((s: any) => ({
                value: s.id,
                label: `${s.doc_no} ${s.contract_no || ''} ${s.period || ''} 最终 ${money(s.final_amount)}`,
              }))}
              placeholder="选择结算单"
            />
          </Form.Item>
          <Form.Item name="doc_date" label="业务日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} maxLength={300} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SettlementManagement;