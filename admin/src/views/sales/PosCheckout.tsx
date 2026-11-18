import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert, Button, Descriptions, Drawer, Empty, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Statistic, Switch, Table, Tabs, Tag, message,
} from 'antd';
import {
  AppstoreOutlined, DollarOutlined, FileTextOutlined, PlusOutlined, PrinterOutlined,
  ReloadOutlined, ShoppingCartOutlined, StopOutlined, SyncOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { useNavigate } from 'react-router-dom';
import Permission from '../../components/auth/Permission';
import { PartnerSelect, StatusTag, money } from '../../components/m3/common';
import { SkuSelect } from '../../views/warehouse/common';
import { posApi } from '../../services/m3Api';

const PAY_METHODS = [
  { label: '现金', value: 'cash' },
  { label: '银行卡', value: 'card' },
  { label: '微信', value: 'wechat' },
  { label: '支付宝', value: 'alipay' },
  { label: '其他', value: 'other' },
];

interface CartLine {
  key: string;
  sku_id: number;
  sku_code: string;
  title: string;
  quantity: number;
  unit_price: number;
  discount_percent: number;
  tax_rate: number;
  description?: string;
}

interface PayLine {
  key: string;
  method: string;
  amount: number;
  tendered?: number;
  reference?: string;
  gateway?: string;
}

const PAY_STATUS_META: Record<string, { color: string; label: string }> = {
  paid: { color: 'green', label: '已收款' },
  pending: { color: 'orange', label: '待确认' },
  failed: { color: 'red', label: '支付失败' },
  cancelled: { color: 'default', label: '已撤销' },
};

const round2 = (v: number) => Math.round((v + Number.EPSILON) * 100) / 100;

const PosCheckout: React.FC = () => {
  const navigate = useNavigate();
  const [terminals, setTerminals] = useState<any[]>([]);
  const [terminalId, setTerminalId] = useState<number | undefined>();
  const [shift, setShift] = useState<any>(null);
  const [summary, setSummary] = useState<any>(null);
  const [shiftLoading, setShiftLoading] = useState(false);

  const [cart, setCart] = useState<CartLine[]>([]);
  const [payments, setPayments] = useState<PayLine[]>([
    { key: 'p1', method: 'cash', amount: 0 },
  ]);
  const [customerId, setCustomerId] = useState<number | undefined>();
  const [note, setNote] = useState('');
  const [checkingOut, setCheckingOut] = useState(false);

  // 键位布局 / 在线收款通道
  const [keys, setKeys] = useState<any[]>([]);
  const [keyColumns, setKeyColumns] = useState(5);
  const [layoutName, setLayoutName] = useState('');
  const [gateways, setGateways] = useState<any[]>([]);
  const [autoPoll, setAutoPoll] = useState(false);

  const [openShiftOpen, setOpenShiftOpen] = useState(false);
  const [openShiftForm] = Form.useForm();
  const [closeShiftOpen, setCloseShiftOpen] = useState(false);
  const [closeShiftForm] = Form.useForm();

  const [orders, setOrders] = useState<any[]>([]);
  const [orderCount, setOrderCount] = useState(0);
  const [orderPage, setOrderPage] = useState(1);
  const [ordersLoading, setOrdersLoading] = useState(false);

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [receiptOpen, setReceiptOpen] = useState(false);
  const [receiptText, setReceiptText] = useState('');
  const [receiptCode, setReceiptCode] = useState('');

  const terminal = useMemo(
    () => terminals.find((t) => t.id === terminalId),
    [terminals, terminalId],
  );

  const totals = useMemo(() => {
    let gross = 0;
    let net = 0;
    let tax = 0;
    cart.forEach((l) => {
      const g = round2(Number(l.quantity || 0) * Number(l.unit_price || 0));
      const effective = Number(l.unit_price || 0) * (1 - Number(l.discount_percent || 0) / 100);
      const n = round2(Number(l.quantity || 0) * effective);
      gross += g;
      net += n;
      tax += round2(n * Number(l.tax_rate || 0));
    });
    return {
      gross: round2(gross),
      net: round2(net),
      tax: round2(tax),
      discount: round2(gross - net),
      total: round2(net + tax),
    };
  }, [cart]);

  const paidTotal = round2(
    payments.reduce((sum, p) => sum + Number(p.amount || 0), 0),
  );

  const loadTerminals = async () => {
    try {
      const res = await posApi.terminals({ page_size: 100 });
      const list = (res.data?.results || []).filter((t: any) => t.is_active);
      setTerminals(list);
      if (!terminalId && list.length) setTerminalId(list[0].id);
    } catch (e: any) {
      message.error(e?.message || '加载收银终端失败');
    }
  };

  const loadShift = async (tid = terminalId) => {
    if (!tid) return;
    setShiftLoading(true);
    try {
      const res = await posApi.currentShift(tid);
      setShift(res.data?.shift || null);
      setSummary(res.data?.summary || null);
    } catch (e: any) {
      message.error(e?.message || '加载班次失败');
    } finally {
      setShiftLoading(false);
    }
  };

  const loadGateways = async () => {
    try {
      const res = await posApi.gateways();
      setGateways(res.data?.gateways || []);
    } catch {
      setGateways([]);
    }
  };

  const applyLayoutData = (data: any) => {
    setKeys((data?.keys || []).filter((k: any) => k.is_active !== false));
    setKeyColumns(data?.columns || 5);
    setLayoutName(data?.layout?.name || '');
  };

  const loadKeys = async (tid = terminalId) => {
    if (!tid) {
      setKeys([]);
      return;
    }
    try {
      const res = await posApi.terminalKeys(tid);
      applyLayoutData(res.data);
    } catch {
      setKeys([]);
    }
  };

  const addSkuWithQty = (
    skuId: number, title: string, code: string, price: number, qty: number,
  ) => {
    setCart((prev) => {
      const existing = prev.find((l) => l.sku_id === skuId);
      if (existing) {
        return prev.map((l) => (l.sku_id === skuId
          ? { ...l, quantity: Number(l.quantity || 0) + qty }
          : l));
      }
      return [
        ...prev,
        {
          key: `${skuId}-${Date.now()}`,
          sku_id: skuId,
          sku_code: code,
          title,
          quantity: qty,
          unit_price: price,
          discount_percent: 0,
          tax_rate: 0,
        },
      ];
    });
  };

  const applyKey = async (k: any) => {
    switch (k.action) {
      case 'product': {
        if (!k.sku) return;
        const qty = Math.max(1, Math.round(Number(k.quantity || 1)));
        addSkuWithQty(
          k.sku, k.product_title || k.sku_code, k.sku_code || '',
          Number(k.sku_price || 0), qty,
        );
        break;
      }
      case 'payment': {
        const existing = payments.find((p) => p.method === k.payment_method);
        if (existing) {
          message.info(`已有「${k.name || existing.method}」支付行，可直接改金额`);
          break;
        }
        const remaining = round2(Math.max(0, totals.total - paidTotal));
        setPayments((prev) => [...prev, {
          key: `p${Date.now()}`,
          method: k.payment_method,
          amount: remaining,
        }]);
        break;
      }
      case 'discount': {
        if (!cart.length) {
          message.warning('购物车为空，无法打折');
          break;
        }
        const percent = Number(k.value);
        if (!(percent > 0 && percent <= 100)) {
          message.warning('折扣键配置无效');
          break;
        }
        setCart((prev) => prev.map((l) => ({
          ...l, discount_percent: round2(100 - percent),
        })));
        break;
      }
      case 'quantity': {
        if (!cart.length) {
          message.warning('购物车为空');
          break;
        }
        const step = Number(k.value || 0);
        const last = cart[cart.length - 1];
        const nextQty = Math.max(1, Math.floor(Number(last.quantity || 0) + step));
        updateCart(last.key, { quantity: nextQty });
        break;
      }
      case 'navigate': {
        if (!k.target_layout) break;
        try {
          const res = await posApi.keyLayoutDetail(k.target_layout);
          applyLayoutData({
            layout: res.data,
            columns: res.data?.columns,
            keys: res.data?.keys || [],
          });
        } catch (e: any) {
          message.error(e?.message || '切换布局失败');
        }
        break;
      }
      case 'finish':
        doCheckout();
        break;
      case 'cancel':
        setCart([]);
        setPayments([{ key: 'p1', method: 'cash', amount: 0 }]);
        break;
      default:
        break;
    }
  };

  const loadOrders = async (p = 1) => {
    setOrdersLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (shift?.id) params.shift_id = shift.id;
      else if (terminalId) params.terminal_id = terminalId;
      const res = await posApi.orders(params);
      setOrders(res.data?.results || []);
      setOrderCount(res.data?.count || 0);
      setOrderPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载销售单失败');
    } finally {
      setOrdersLoading(false);
    }
  };

  useEffect(() => {
    loadTerminals();
    loadGateways();
  }, []);

  useEffect(() => {
    if (terminalId) {
      loadShift(terminalId);
      loadOrders(1);
      loadKeys(terminalId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [terminalId]);

  const pendingPayments = useMemo(
    () => (detail?.payments || []).filter((p: any) => p.status === 'pending'),
    [detail],
  );

  useEffect(() => {
    if (!autoPoll || !detailOpen || !detail?.id || !pendingPayments.length) {
      return undefined;
    }
    const timer = setInterval(() => { syncOrder(detail.id, true); }, 6000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoPoll, detailOpen, detail?.id, pendingPayments.length]);

  useEffect(() => {
    if (shift?.id) loadOrders(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shift?.id]);

  const addSku = (skuId: number, opt: any) => {
    if (!skuId) return;
    const sku = opt?.sku || {};
    if (cart.some((l) => l.sku_id === skuId)) {
      message.warning('同一 SKU 请直接修改数量');
      return;
    }
    setCart((prev) => [
      ...prev,
      {
        key: `${skuId}-${Date.now()}`,
        sku_id: skuId,
        sku_code: sku.code || '',
        title: opt?.label || sku.code || '',
        quantity: 1,
        unit_price: Number(sku.price || 0),
        discount_percent: 0,
        tax_rate: 0,
      },
    ]);
  };

  const updateCart = (key: string, patch: Partial<CartLine>) => {
    setCart((prev) => prev.map((l) => (l.key === key ? { ...l, ...patch } : l)));
  };

  const fillPayments = () => {
    setPayments([{ key: 'p1', method: 'cash', amount: totals.total }]);
  };

  const doOpenShift = async () => {
    if (!terminalId) return;
    const values = await openShiftForm.validateFields();
    try {
      const res = await posApi.openShift({
        terminal_id: terminalId,
        opening_cash: values.opening_cash || 0,
        note: values.note || '',
      });
      setShift(res.data?.shift || null);
      setSummary(res.data?.summary || null);
      setOpenShiftOpen(false);
      message.success('开班成功');
    } catch (e: any) {
      message.error(e?.message || '开班失败');
    }
  };

  const doCloseShift = async () => {
    if (!shift) return;
    const values = await closeShiftForm.validateFields();
    try {
      const res = await posApi.closeShift(shift.id, {
        counted_cash: values.counted_cash,
        note: values.note || '',
      });
      setShift(res.data?.shift || null);
      setSummary(res.data?.summary || null);
      setCloseShiftOpen(false);
      message.success('班结完成');
    } catch (e: any) {
      message.error(e?.message || '班结失败');
    }
  };

  const doCheckout = async () => {
    if (!terminalId) {
      message.warning('请选择收银终端');
      return;
    }
    if (!shift || shift.status !== 'open') {
      message.warning('请先开班再收银');
      return;
    }
    if (!cart.length) {
      message.warning('购物车为空');
      return;
    }
    if (paidTotal !== totals.total) {
      message.warning(`支付合计 ${paidTotal.toFixed(2)} 与应收 ${totals.total.toFixed(2)} 不一致`);
      return;
    }
    setCheckingOut(true);
    try {
      const res = await posApi.checkout({
        terminal_id: terminalId,
        shift_id: shift.id,
        customer_id: customerId || undefined,
        doc_date: dayjs().format('YYYY-MM-DD'),
        note,
        lines: cart.map((l) => ({
          sku_id: l.sku_id,
          quantity: l.quantity,
          unit_price: l.unit_price,
          discount_percent: l.discount_percent,
          tax_rate: l.tax_rate,
          description: l.description || '',
        })),
        payments: payments.map((p) => ({
          method: p.method,
          amount: p.amount,
          tendered: p.gateway
            ? p.amount
            : (p.tendered === undefined || p.tendered === null ? p.amount : p.tendered),
          gateway: p.gateway || '',
          reference: p.reference || '',
        })),
      });
      const order = res.data;
      message.success(`收银完成 ${order?.code || ''}`);
      setCart([]);
      setPayments([{ key: 'p1', method: 'cash', amount: 0 }]);
      setNote('');
      setCustomerId(undefined);
      loadShift();
      loadOrders(1);
      const pending = (order?.payments || []).filter((p: any) => p.status === 'pending');
      if (pending.length) {
        message.info(`有 ${pending.length} 笔在线收款待确认，请顾客扫码支付后查单确认`);
        openDetail(order);
      } else if (order?.id) {
        openReceipt(order);
      }
    } catch (e: any) {
      message.error(e?.message || '收银失败');
    } finally {
      setCheckingOut(false);
    }
  };

  const syncOrder = async (orderId: number, silent = false) => {
    try {
      const res = await posApi.orderSync(orderId);
      setDetail(res.data?.order || null);
      loadShift();
      loadOrders(orderPage);
      if (!silent) {
        const results = res.data?.sync?.results || [];
        const settled = results.filter((r: any) => r.paid && !r.already).length;
        const errors = results.filter((r: any) => r.error);
        if (settled) message.success(`已确认 ${settled} 笔在线收款`);
        else if (errors.length) message.warning(errors[0].error);
        else message.info('通道暂未返回支付成功，请稍后再查');
      }
    } catch (e: any) {
      if (!silent) message.error(e?.message || '查单失败');
    }
  };

  const queryPayment = async (paymentId: number) => {
    try {
      const res = await posApi.queryPayment(paymentId);
      const result = res.data?.result || {};
      if (result.paid) {
        message.success(result.already ? '该笔已确认' : '查单成功，已落财务收款');
      } else {
        message.info(`通道状态：${result.trade_state || '未支付'}`);
      }
      setDetail(res.data?.order || null);
      loadShift();
      loadOrders(orderPage);
    } catch (e: any) {
      message.error(e?.message || '查单失败');
    }
  };

  const cancelPayment = async (paymentId: number) => {
    try {
      const res = await posApi.cancelPayment(paymentId, { reason: '收银员撤销' });
      setDetail(res.data?.order || null);
      loadShift();
      loadOrders(orderPage);
      message.success('已撤销该笔在线收款（应收保留为客户欠款）');
    } catch (e: any) {
      message.error(e?.message || '撤销失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    try {
      const res = await posApi.orderDetail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载销售单失败');
    }
  };

  const openReceipt = async (record: any) => {
    setReceiptCode(record.code || '');
    setReceiptText('加载中…');
    setReceiptOpen(true);
    try {
      const res = await fetch(`/api/sales/pos/orders/${record.id}/receipt/`, {
        credentials: 'include',
      });
      if (!res.ok) throw new Error(`${res.status}`);
      setReceiptText(await res.text());
    } catch (e: any) {
      setReceiptText(`小票加载失败：${e?.message || ''}`);
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>POS 收银</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            开班 → 加购 → 收款（出库 + 开票 + 生成应收一并完成）→ 班结
          </div>
        </div>
        <Space>
          <Select
            style={{ width: 240 }}
            placeholder="选择收银终端"
            value={terminalId}
            options={terminals.map((t: any) => ({
              label: `${t.name}（${t.warehouse_name || ''}）`,
              value: t.id,
            }))}
            onChange={setTerminalId}
          />
          <Button
            icon={<ReloadOutlined />}
            onClick={() => { loadShift(); loadOrders(orderPage); }}
          >
            刷新
          </Button>
          <Permission required="sales:terminal:view">
            <Button onClick={() => navigate('/sales/pos-terminals')}>
              终端管理
            </Button>
          </Permission>
        </Space>
      </div>

      {!terminals.length && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message="还没有可用的收银终端"
          description="请先在「POS 终端」页面创建终端（绑定仓库，可选价目表/默认客户/币种）。"
        />
      )}

      {terminal && (
        <div
          style={{
            background: '#fff', border: '1px solid #f0f0f0', borderRadius: 8,
            padding: 16, marginBottom: 16,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <Space size="large" wrap>
              <span>
                <b>{terminal.name}</b>
                <span style={{ color: '#888', marginLeft: 8 }}>仓库：{terminal.warehouse_name}</span>
              </span>
              {shift ? (
                <Tag color={shift.status === 'open' ? 'green' : 'default'}>
                  {shift.status === 'open' ? '营业中' : '已班结'} · {shift.code}
                </Tag>
              ) : (
                <Tag color="orange">未开班</Tag>
              )}
              {shift && (
                <Space size="large" wrap>
                  <Statistic title="销售笔数" value={summary?.sales_count ?? shift.sales_count} />
                  <Statistic
                    title="销售金额" value={Number(summary?.sales_total ?? shift.sales_total)}
                    precision={2}
                  />
                  <Statistic
                    title="现金收款" value={Number(summary?.cash_total ?? shift.cash_total)}
                    precision={2}
                  />
                  <Statistic
                    title="非现金" value={Number(summary?.non_cash_total ?? shift.non_cash_total)}
                    precision={2}
                  />
                  <Statistic
                    title="应有现金" value={Number(summary?.expected_cash ?? shift.expected_cash)}
                    precision={2}
                  />
                </Space>
              )}
            </Space>
            <Space>
              {!shift || shift.status !== 'open' ? (
                <Permission required="sales:pos:open">
                  <Button
                    type="primary"
                    icon={<DollarOutlined />}
                    loading={shiftLoading}
                    onClick={() => {
                      openShiftForm.resetFields();
                      openShiftForm.setFieldsValue({ opening_cash: 0 });
                      setOpenShiftOpen(true);
                    }}
                  >
                    开班
                  </Button>
                </Permission>
              ) : (
                <Permission required="sales:pos:close">
                  <Button
                    danger
                    icon={<StopOutlined />}
                    onClick={() => {
                      closeShiftForm.resetFields();
                      closeShiftForm.setFieldsValue({
                        counted_cash: Number(summary?.expected_cash ?? shift.expected_cash),
                      });
                      setCloseShiftOpen(true);
                    }}
                  >
                    班结
                  </Button>
                </Permission>
              )}
            </Space>
          </div>
        </div>
      )}

      {terminal && summary?.pending_count > 0 && (
        <Alert
          type="warning"
          showIcon
          style={{ marginBottom: 16 }}
          message={`本班次有 ${summary.pending_count} 笔在线收款待确认（合计 ${money(summary.pending_total)}）`}
          description="班结前需在「销售单」详情里查单确认到账，或撤销该笔（撤销后应收保留为客户欠款）。"
        />
      )}

      <Tabs
        items={[
          {
            key: 'checkout',
            label: <span><ShoppingCartOutlined /> 收银</span>,
            children: (
              <>
                {keys.length > 0 && (
                  <div style={{ marginBottom: 12 }}>
                    <div
                      style={{
                        display: 'flex', justifyContent: 'space-between',
                        alignItems: 'center', marginBottom: 6,
                      }}
                    >
                      <span style={{ fontWeight: 600 }}>
                        <AppstoreOutlined /> {layoutName || '快速键位'}
                      </span>
                      <Button size="small" type="link" onClick={() => loadKeys()}>
                        刷新键位
                      </Button>
                    </div>
                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: `repeat(${keyColumns}, minmax(0, 1fr))`,
                        gap: 8,
                      }}
                    >
                      {keys.map((k: any) => (
                        <Button
                          key={k.id}
                          type={k.action === 'finish' ? 'primary' : 'default'}
                          danger={k.action === 'cancel'}
                          style={{
                            gridColumn: `span ${Math.min(Number(k.span || 1), keyColumns)}`,
                            height: 54, textAlign: 'center', whiteSpace: 'normal',
                          }}
                          onClick={() => applyKey(k)}
                        >
                          <div style={{ fontWeight: 600 }}>{k.name}</div>
                          {k.action === 'product' && (
                            <div style={{ fontSize: 11, color: '#999' }}>
                              {money(k.sku_price)}
                            </div>
                          )}
                        </Button>
                      ))}
                    </div>
                  </div>
                )}
                <Space style={{ marginBottom: 12 }} wrap>
                  <div style={{ width: 320 }}>
                    <SkuSelect value={undefined} onChange={addSku} placeholder="搜索商品加购" />
                  </div>
                  <div style={{ width: 220 }}>
                    <PartnerSelect
                      type="customer"
                      value={customerId}
                      onChange={(v: number) => setCustomerId(v)}
                      placeholder="客户（留空=散客/终端默认）"
                    />
                  </div>
                  <span style={{ color: '#888', fontSize: 12 }}>
                    单价留 0 可手工改价；数量为整数基本单位
                  </span>
                </Space>

                <Table
                  rowKey="key"
                  dataSource={cart}
                  pagination={false}
                  size="small"
                  locale={{ emptyText: <Empty description="购物车为空，搜索商品加购" /> }}
                  columns={[
                    { title: 'SKU', dataIndex: 'sku_code', width: 120 },
                    {
                      title: '商品', dataIndex: 'title',
                      render: (v: string, r: CartLine) => (
                        <Input
                          size="small"
                          value={r.description || v}
                          onChange={(e) => updateCart(r.key, { description: e.target.value })}
                        />
                      ),
                    },
                    {
                      title: '数量', dataIndex: 'quantity', width: 110,
                      render: (v: number, r: CartLine) => (
                        <InputNumber
                          size="small" min={1} precision={0} value={v}
                          onChange={(val) => updateCart(r.key, { quantity: Number(val || 0) })}
                          style={{ width: '100%' }}
                        />
                      ),
                    },
                    {
                      title: '单价', dataIndex: 'unit_price', width: 120,
                      render: (v: number, r: CartLine) => (
                        <InputNumber
                          size="small" min={0} precision={2} value={v}
                          onChange={(val) => updateCart(r.key, { unit_price: Number(val || 0) })}
                          style={{ width: '100%' }}
                        />
                      ),
                    },
                    {
                      title: '折扣%', dataIndex: 'discount_percent', width: 90,
                      render: (v: number, r: CartLine) => (
                        <InputNumber
                          size="small" min={0} max={100} precision={2} value={v}
                          onChange={(val) => updateCart(r.key, { discount_percent: Number(val || 0) })}
                          style={{ width: '100%' }}
                        />
                      ),
                    },
                    {
                      title: '税率', dataIndex: 'tax_rate', width: 90,
                      render: (v: number, r: CartLine) => (
                        <InputNumber
                          size="small" min={0} max={0.99} step={0.01} precision={2} value={v}
                          onChange={(val) => updateCart(r.key, { tax_rate: Number(val || 0) })}
                          style={{ width: '100%' }}
                        />
                      ),
                    },
                    {
                      title: '金额', key: 'amount', width: 110,
                      render: (_: any, r: CartLine) => money(
                        round2(Number(r.quantity) * Number(r.unit_price) *
                          (1 - Number(r.discount_percent) / 100)),
                      ),
                    },
                    {
                      title: '', key: 'del', width: 60,
                      render: (_: any, r: CartLine) => (
                        <Button
                          type="link" size="small" danger
                          onClick={() => setCart((prev) => prev.filter((l) => l.key !== r.key))}
                        >
                          移除
                        </Button>
                      ),
                    },
                  ]}
                />

                <div
                  style={{
                    marginTop: 16, display: 'grid', gridTemplateColumns: '1.3fr 1fr',
                    gap: 24, alignItems: 'start',
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 600, marginBottom: 8 }}>收款</div>
                    {payments.map((p, idx) => (
                      <Space key={p.key} style={{ display: 'flex', marginBottom: 8 }} align="baseline">
                        <Select
                          style={{ width: 120 }}
                          value={p.method}
                          options={PAY_METHODS}
                          onChange={(v) => setPayments((prev) => prev.map((x) => (
                            x.key === p.key
                              ? { ...x, method: v, gateway: undefined, tendered: undefined }
                              : x
                          )))}
                        />
                        {(() => {
                          const gw = gateways.find(
                            (g: any) => g.method === p.method && g.enabled,
                          );
                          if (!gw) return null;
                          return (
                            <Select
                              style={{ width: 150 }}
                              value={p.gateway || ''}
                              options={[
                                { label: '线下即时收款', value: '' },
                                { label: `在线·${gw.gateway_label || gw.gateway}`, value: gw.gateway },
                              ]}
                              onChange={(v) => setPayments((prev) => prev.map((x) => (
                                x.key === p.key
                                  ? { ...x, gateway: v || undefined, tendered: v ? undefined : x.tendered }
                                  : x
                              )))}
                            />
                          );
                        })()}
                        <InputNumber
                          placeholder="金额" min={0} precision={2} value={p.amount}
                          onChange={(v) => setPayments((prev) => prev.map((x) => (
                            x.key === p.key ? { ...x, amount: Number(v || 0) } : x
                          )))}
                        />
                        {p.method === 'cash' && !p.gateway && (
                          <InputNumber
                            placeholder="实收" min={0} precision={2} value={p.tendered}
                            onChange={(v) => setPayments((prev) => prev.map((x) => (
                              x.key === p.key ? { ...x, tendered: Number(v || 0) } : x
                            )))}
                          />
                        )}
                        <Input
                          placeholder="参考号" style={{ width: 120 }} value={p.reference}
                          onChange={(e) => setPayments((prev) => prev.map((x) => (
                            x.key === p.key ? { ...x, reference: e.target.value } : x
                          )))}
                        />
                        {payments.length > 1 && (
                          <Button
                            type="link" danger size="small"
                            onClick={() => setPayments((prev) => prev.filter((x) => x.key !== p.key))}
                          >
                            删除
                          </Button>
                        )}
                        {idx === 0 && (
                          <Button type="link" size="small" onClick={fillPayments}>
                            按应收填充
                          </Button>
                        )}
                      </Space>
                    ))}
                    <Button
                      icon={<PlusOutlined />}
                      onClick={() => setPayments((prev) => [
                        ...prev,
                        { key: `p${Date.now()}`, method: 'wechat', amount: 0 },
                      ])}
                    >
                      添加支付方式
                    </Button>
                    <div style={{ marginTop: 8 }}>
                      <Input
                        placeholder="订单备注"
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                      />
                    </div>
                  </div>

                  <div
                    style={{
                      background: '#fafafa', border: '1px solid #f0f0f0',
                      borderRadius: 8, padding: 16,
                    }}
                  >
                    <Descriptions column={1} size="small">
                      <Descriptions.Item label="原价合计">{money(totals.gross)}</Descriptions.Item>
                      <Descriptions.Item label="折扣">{money(totals.discount)}</Descriptions.Item>
                      <Descriptions.Item label="不含税">{money(totals.net)}</Descriptions.Item>
                      <Descriptions.Item label="税额">{money(totals.tax)}</Descriptions.Item>
                    </Descriptions>
                    <div style={{ fontSize: 26, fontWeight: 700, margin: '8px 0' }}>
                      应收 {money(totals.total)}
                    </div>
                    <div
                      style={{
                        color: paidTotal === totals.total ? '#52c41a' : '#fa8c16',
                        marginBottom: 12,
                      }}
                    >
                      已收 {money(paidTotal)}
                      {paidTotal === totals.total ? '（已平）' : '（未平）'}
                    </div>
                    <Permission required="sales:pos:checkout">
                      <Button
                        type="primary" block size="large" loading={checkingOut}
                        disabled={!shift || shift.status !== 'open'}
                        onClick={doCheckout}
                      >
                        收款 {money(totals.total)}
                      </Button>
                    </Permission>
                  </div>
                </div>
              </>
            ),
          },
          {
            key: 'orders',
            label: <span><FileTextOutlined /> 销售单</span>,
            children: (
              <Table
                rowKey="id"
                loading={ordersLoading}
                dataSource={orders}
                size="small"
                pagination={{
                  current: orderPage, pageSize: 20, total: orderCount,
                  showSizeChanger: false, onChange: (p) => loadOrders(p),
                }}
                columns={[
                  { title: '单号', dataIndex: 'code', width: 170 },
                  { title: '班次', dataIndex: 'shift_code', width: 150 },
                  { title: '终端', dataIndex: 'terminal_name', width: 130 },
                  { title: '客户', dataIndex: 'customer_name', width: 140, render: (v: string) => v || '-' },
                  { title: '日期', dataIndex: 'doc_date', width: 110 },
                  { title: '金额', dataIndex: 'total_amount', width: 110, render: (v: any) => money(v) },
                  { title: '已收', dataIndex: 'paid_amount', width: 110, render: (v: any) => money(v) },
                  { title: '找零', dataIndex: 'change_amount', width: 90, render: (v: any) => money(v) },
                  { title: '发票', dataIndex: 'invoice_doc_no', width: 150, render: (v: string) => v || '-' },
                  { title: '收银员', dataIndex: 'cashier_name', width: 110 },
                  {
                    title: '操作', key: 'action', width: 150,
                    render: (_: any, record: any) => (
                      <Space size={0}>
                        <Button type="link" size="small" onClick={() => openDetail(record)}>详情</Button>
                        <Button
                          type="link" size="small" icon={<PrinterOutlined />}
                          onClick={() => openReceipt(record)}
                        >
                          小票
                        </Button>
                      </Space>
                    ),
                  },
                ]}
              />
            ),
          },
        ]}
      />

      <Modal
        title="开班"
        open={openShiftOpen}
        onCancel={() => setOpenShiftOpen(false)}
        onOk={doOpenShift}
        destroyOnClose
      >
        <Form form={openShiftForm} layout="vertical">
          <Form.Item name="opening_cash" label="备用金（期初现金）">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`班结 ${shift?.code || ''}`}
        open={closeShiftOpen}
        onCancel={() => setCloseShiftOpen(false)}
        onOk={doCloseShift}
        destroyOnClose
      >
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 12 }}
          message={`应有现金 ${money(summary?.expected_cash)}，请清点后填写实点现金`}
        />
        <Form form={closeShiftForm} layout="vertical">
          <Form.Item
            name="counted_cash" label="实点现金"
            rules={[{ required: true, message: '请填写实点现金' }]}
          >
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`POS 销售单 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={820}
      >
        {detail && (
          <>
            {pendingPayments.length > 0 && (
              <Alert
                type="warning"
                showIcon
                style={{ marginBottom: 12 }}
                message={`有 ${pendingPayments.length} 笔在线收款待确认`}
                description={(
                  <Space wrap>
                    <span>顾客完成扫码支付后再查单；查单成功会自动生成财务收款并核销应收。</span>
                    <Button size="small" icon={<SyncOutlined />} onClick={() => syncOrder(detail.id)}>
                      整单查单
                    </Button>
                    <span style={{ marginLeft: 8 }}>自动查单</span>
                    <Switch size="small" checked={autoPoll} onChange={setAutoPoll} />
                  </Space>
                )}
              />
            )}
            <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">
                <StatusTag status={detail.status} display={detail.status_display} />
              </Descriptions.Item>
              <Descriptions.Item label="终端">{detail.terminal_name}</Descriptions.Item>
              <Descriptions.Item label="班次">{detail.shift_code}</Descriptions.Item>
              <Descriptions.Item label="客户">{detail.customer_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="收银员">{detail.cashier_name || '-'}</Descriptions.Item>
              <Descriptions.Item label="日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="不含税">{money(detail.subtotal)}</Descriptions.Item>
              <Descriptions.Item label="税额">{money(detail.tax_amount)}</Descriptions.Item>
              <Descriptions.Item label="价税合计">{money(detail.total_amount)}</Descriptions.Item>
              <Descriptions.Item label="出库单">{detail.inout_doc_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="发票">{detail.invoice_doc_no || '-'}</Descriptions.Item>
              <Descriptions.Item label="收款">{money(detail.paid_amount)}</Descriptions.Item>
            </Descriptions>
            <div style={{ fontWeight: 600, marginBottom: 8 }}>商品</div>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              style={{ marginBottom: 16 }}
              columns={[
                { title: '行号', dataIndex: 'line_no', width: 55 },
                { title: 'SKU', dataIndex: 'sku_code', width: 120 },
                { title: '商品', dataIndex: 'product_title' },
                { title: '数量', dataIndex: 'quantity', width: 80 },
                { title: '单价', dataIndex: 'unit_price', width: 100, render: (v: any) => money(v) },
                { title: '折扣%', dataIndex: 'discount_percent', width: 80 },
                { title: '税率', dataIndex: 'tax_rate', width: 70 },
                { title: '金额', dataIndex: 'amount', width: 100, render: (v: any) => money(v) },
              ]}
            />
            <div style={{ fontWeight: 600, marginBottom: 8 }}>收款</div>
            <Table
              rowKey="id"
              dataSource={detail.payments || []}
              pagination={false}
              size="small"
              columns={[
                { title: '方式', dataIndex: 'method_display', width: 90 },
                {
                  title: '状态', dataIndex: 'status', width: 100,
                  render: (v: string, row: any) => {
                    const meta = PAY_STATUS_META[v] || { color: 'default', label: v };
                    return <Tag color={meta.color}>{row.status_display || meta.label}</Tag>;
                  },
                },
                {
                  title: '通道', dataIndex: 'gateway_label', width: 110,
                  render: (v: string, row: any) => (row.gateway ? (v || row.gateway) : '线下'),
                },
                { title: '金额', dataIndex: 'amount', width: 100, render: (v: any) => money(v) },
                { title: '实收', dataIndex: 'tendered', width: 100, render: (v: any) => money(v) },
                { title: '找零', dataIndex: 'change', width: 90, render: (v: any) => money(v) },
                {
                  title: '参考号/通道流水', dataIndex: 'reference', width: 180,
                  render: (v: string, row: any) => (
                    <div style={{ fontSize: 12 }}>
                      <div>{v || '-'}</div>
                      {row.transaction_id && (
                        <div style={{ color: '#999' }}>{row.transaction_id}</div>
                      )}
                    </div>
                  ),
                },
                {
                  title: '财务收款单', dataIndex: 'finance_payment_doc_no', width: 140,
                  render: (v: string) => v || '-',
                },
                {
                  title: '操作', key: 'action', width: 120,
                  render: (_: any, row: any) => (row.status === 'pending' ? (
                    <Space size={0}>
                      <Button type="link" size="small" onClick={() => queryPayment(row.id)}>查单</Button>
                      <Popconfirm
                        title="撤销该笔在线收款？"
                        description="撤销后应收保留为客户欠款，不自动清账"
                        onConfirm={() => cancelPayment(row.id)}
                      >
                        <Button type="link" size="small" danger>撤销</Button>
                      </Popconfirm>
                    </Space>
                  ) : '-'),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title={`小票 ${receiptCode}`}
        open={receiptOpen}
        onCancel={() => setReceiptOpen(false)}
        footer={(
          <Space>
            <Button onClick={() => setReceiptOpen(false)}>关闭</Button>
            <Button type="primary" onClick={() => window.print()}>打印</Button>
          </Space>
        )}
        width={420}
      >
        <pre
          style={{
            fontFamily: 'Menlo, Consolas, monospace', fontSize: 12, whiteSpace: 'pre-wrap',
            background: '#fafafa', padding: 12, borderRadius: 6, margin: 0,
          }}
        >
          {receiptText}
        </pre>
      </Modal>
    </div>
  );
};

export default PosCheckout;