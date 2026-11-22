// M6-4 竞拍管理：场次/标的、保证金、英式/密封出价、截标授标与成交转合同
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tag, message,
} from 'antd';
import {
  EyeOutlined, PlusOutlined, ReloadOutlined, SendOutlined, TrophyOutlined,
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const AUCTION_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  published: { label: '已发布', color: 'blue' },
  bidding: { label: '竞价中', color: 'processing' },
  closed: { label: '已截标', color: 'orange' },
  awarded: { label: '已授标', color: 'green' },
  cancelled: { label: '已取消', color: 'red' },
};

const LOT_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  active: { label: '竞价中', color: 'processing' },
  sold: { label: '已成交', color: 'green' },
  unsold: { label: '流拍', color: 'orange' },
  cancelled: { label: '已取消', color: 'red' },
};

const DEPOSIT_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待缴纳', color: 'default' },
  paid: { label: '已缴纳', color: 'processing' },
  refunded: { label: '已退还', color: 'orange' },
  forfeited: { label: '已没收', color: 'red' },
  converted: { label: '已转定金', color: 'green' },
};

const tag = (map: Record<string, { label: string; color: string }>, value: string, display?: string) => (
  <Tag color={map[value]?.color || 'default'}>{display || map[value]?.label || value || '-'}</Tag>
);

const iso = (value?: Dayjs | null) => (value ? value.toISOString() : null);

const AuctionManagement: React.FC = () => {
  const [meta, setMeta] = useState<any>({});
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [results, setResults] = useState<any[]>([]);

  const [createOpen, setCreateOpen] = useState(false);
  const [createForm] = Form.useForm();

  const [bidOpen, setBidOpen] = useState(false);
  const [bidForm] = Form.useForm();
  const [bidLot, setBidLot] = useState<any>(null);

  const [depositOpen, setDepositOpen] = useState(false);
  const [depositForm] = Form.useForm();

  const [lotOpen, setLotOpen] = useState(false);
  const [lotForm] = Form.useForm();

  const partnerOptions = useMemo(
    () => (meta.partners || []).map((p: any) => ({
      value: p.id, label: `${p.code || ''} ${p.name}`,
    })),
    [meta],
  );
  const skuOptions = useMemo(
    () => (meta.skus || []).map((s: any) => ({
      value: s.id, label: `${s.code || ''} ${s.name}`,
    })),
    [meta],
  );
  const uomOptions = useMemo(
    () => (meta.uoms || []).map((u: any) => ({
      value: u.id, label: `${u.symbol} ${u.name}`,
    })),
    [meta],
  );
  const currencyOptions = useMemo(
    () => (meta.currencies || []).map((c: any) => ({
      value: c.id, label: `${c.code} ${c.name}`,
    })),
    [meta],
  );

  const loadBase = async () => {
    try {
      const res = await tradeApi.meta();
      setMeta(res.data || {});
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const loadList = async (p = 1, f = filter, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.auctions(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载竞拍场次失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadBase();
    loadList(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshDetail = async (id: number) => {
    try {
      const [auctionRes, resultRes] = await Promise.all([
        tradeApi.auction(id), tradeApi.auctionResults(id),
      ]);
      setDetail(auctionRes.data);
      setResults(resultRes.data || []);
    } catch (e: any) {
      message.error(e?.message || '加载竞拍详情失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    setResults([]);
    await refreshDetail(record.id);
  };

  const openCreate = () => {
    createForm.resetFields();
    createForm.setFieldsValue({
      mode: 'english', deposit_ratio: 10,
      extension_window_minutes: 3, extension_minutes: 3,
      start_at: dayjs().add(1, 'hour'), end_at: dayjs().add(1, 'day'),
      lots: [{ min_increment: 1, buy_now_price: 0, reserve_price: 0, deposit_amount: 0 }],
    });
    setCreateOpen(true);
  };

  const submitCreate = async () => {
    const values = await createForm.validateFields();
    try {
      const payload = {
        title: values.title,
        mode: values.mode,
        start_at: iso(values.start_at),
        end_at: iso(values.end_at),
        currency_id: values.currency_id,
        deposit_ratio: values.deposit_ratio ?? 10,
        extension_window_minutes: values.extension_window_minutes ?? 3,
        extension_minutes: values.extension_minutes ?? 3,
        note: values.note || '',
        lots: (values.lots || []).map((row: any) => ({
          sku_id: row.sku_id, qty: row.qty, uom_id: row.uom_id,
          start_price: row.start_price, min_increment: row.min_increment ?? 0,
          buy_now_price: row.buy_now_price ?? 0,
          reserve_price: row.reserve_price ?? 0,
          deposit_amount: row.deposit_amount ?? 0,
        })),
      };
      const res = await tradeApi.createAuction(payload);
      message.success('竞拍场次已创建');
      setCreateOpen(false);
      loadList(1);
      setDetailOpen(true);
      setDetail(res.data);
      setResults([]);
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const runAction = async (action: string, label: string) => {
    if (!detail) return;
    try {
      await tradeApi.auctionAction(detail.id, action);
      message.success(`${label}成功`);
      await refreshDetail(detail.id);
      loadList(page);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openBid = (lot: any) => {
    setBidLot(lot);
    bidForm.resetFields();
    bidForm.setFieldsValue({ qty: Number(lot.qty) });
    setBidOpen(true);
  };

  const submitBid = async () => {
    if (!bidLot) return;
    const values = await bidForm.validateFields();
    try {
      await tradeApi.placeBid(bidLot.id, {
        partner_id: values.partner_id, price: values.price,
        qty: values.qty,
      });
      message.success('出价成功');
      setBidOpen(false);
      await refreshDetail(bidLot.auction);
    } catch (e: any) {
      message.error(e?.message || '出价失败');
    }
  };

  const openDeposit = (lot: any) => {
    depositForm.resetFields();
    depositForm.setFieldsValue({ lot_id: lot.id });
    setDepositOpen(true);
  };

  const submitDeposit = async () => {
    if (!detail) return;
    const values = await depositForm.validateFields();
    try {
      await tradeApi.createAuctionDeposit(detail.id, {
        lot_id: values.lot_id, partner_id: values.partner_id,
        amount: values.amount || undefined, note: values.note || '',
      });
      message.success('保证金已登记，请缴纳');
      setDepositOpen(false);
      await refreshDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '登记保证金失败');
    }
  };

  const depositAction = async (record: any, action: string, label: string) => {
    try {
      await tradeApi.auctionDepositAction(record.id, action);
      message.success(`${label}成功`);
      if (detail) await refreshDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openLot = () => {
    lotForm.resetFields();
    lotForm.setFieldsValue({ min_increment: 1, buy_now_price: 0, reserve_price: 0, deposit_amount: 0 });
    setLotOpen(true);
  };

  const submitLot = async () => {
    if (!detail) return;
    const values = await lotForm.validateFields();
    try {
      await tradeApi.createAuctionLot(detail.id, {
        sku_id: values.sku_id, qty: values.qty, uom_id: values.uom_id,
        start_price: values.start_price, min_increment: values.min_increment ?? 0,
        buy_now_price: values.buy_now_price ?? 0,
        reserve_price: values.reserve_price ?? 0,
        deposit_amount: values.deposit_amount ?? 0,
      });
      message.success('标的已添加');
      setLotOpen(false);
      await refreshDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '添加标的失败');
    }
  };

  const columns = [
    { title: '场次编号', dataIndex: 'code', width: 160 },
    { title: '场次名称', dataIndex: 'title', width: 220, ellipsis: true },
    {
      title: '方式', dataIndex: 'mode', width: 110,
      render: (v: string, row: any) => row.mode_display || (v === 'sealed' ? '密封报价' : '英式增价'),
    },
    { title: '开始', dataIndex: 'start_at', width: 170, render: (v: string) => v?.slice(0, 16).replace('T', ' ') },
    { title: '截止', dataIndex: 'end_at', width: 170, render: (v: string) => v?.slice(0, 16).replace('T', ' ') },
    { title: '保证金比例', dataIndex: 'deposit_ratio', width: 110, align: 'right' as const, render: (v: string) => `${v}%` },
    {
      title: '标的', width: 110, align: 'center' as const,
      render: (_: any, row: any) => `${row.sold_count || 0}/${row.lot_count || 0}`,
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(AUCTION_STATUS, v, row.status_display),
    },
    {
      title: '操作', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button size="small" icon={<EyeOutlined />} onClick={() => openDetail(row)}>详情</Button>
      ),
    },
  ];

  const lotColumns = [
    { title: '序号', dataIndex: 'line_no', width: 70 },
    {
      title: '物料', width: 180, ellipsis: true,
      render: (_: any, row: any) => `${row.sku_code || ''} ${row.sku_name || ''}`,
    },
    {
      title: '数量', dataIndex: 'qty', width: 130, align: 'right' as const,
      render: (v: string, row: any) => `${v} ${row.uom_symbol || ''}`,
    },
    { title: '起拍价', dataIndex: 'start_price', width: 110, align: 'right' as const, render: (v: string) => money(v) },
    { title: '当前价', dataIndex: 'current_price', width: 110, align: 'right' as const, render: (v: string) => <strong>{money(v)}</strong> },
    { title: '保留价', dataIndex: 'reserve_price', width: 110, align: 'right' as const, render: (v: string) => (Number(v) > 0 ? money(v) : '-') },
    { title: '保证金', dataIndex: 'deposit_due', width: 110, align: 'right' as const, render: (v: string) => money(v) },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(LOT_STATUS, v, row.status_display),
    },
    {
      title: '中标', width: 180, ellipsis: true,
      render: (_: any, row: any) => (row.result ? `${row.result.winner_name} / ${money(row.result.deal_price)}` : '-'),
    },
    {
      title: '操作', width: 190, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space size="small">
          <Permission required="trade:auction:bid">
            <Button size="small" type="link" disabled={row.status !== 'active'} onClick={() => openBid(row)}>出价</Button>
            <Button size="small" type="link" disabled={row.status !== 'active'} onClick={() => openDeposit(row)}>保证金</Button>
          </Permission>
        </Space>
      ),
    },
  ];

  const depositColumns = [
    { title: '客户', dataIndex: 'partner_name', width: 180, ellipsis: true },
    { title: '标的序号', dataIndex: 'lot_no', width: 90 },
    { title: '金额', dataIndex: 'amount', width: 120, align: 'right' as const, render: (v: string) => money(v) },
    {
      title: '状态', dataIndex: 'status', width: 110,
      render: (v: string, row: any) => tag(DEPOSIT_STATUS, v, row.status_display),
    },
    { title: '缴纳时间', dataIndex: 'paid_at', width: 170, render: (v: string) => (v ? v.slice(0, 16).replace('T', ' ') : '-') },
    {
      title: '操作', width: 190, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space size="small">
          <Permission required="trade:auction:bid">
            {row.status === 'pending' && (
              <Button size="small" type="link" onClick={() => depositAction(row, 'pay', '缴纳')}>缴纳</Button>
            )}
          </Permission>
          <Permission required="trade:auction:deposit">
            {row.status === 'paid' && (
              <>
                <Popconfirm title="确认退还该保证金？" onConfirm={() => depositAction(row, 'refund', '退还')}>
                  <Button size="small" type="link">退还</Button>
                </Popconfirm>
                <Popconfirm title="确认没收该保证金？" onConfirm={() => depositAction(row, 'forfeit', '没收')}>
                  <Button size="small" type="link" danger>没收</Button>
                </Popconfirm>
              </>
            )}
          </Permission>
        </Space>
      ),
    },
  ];

  const resultColumns = [
    { title: '标的序号', dataIndex: 'lot_no', width: 90 },
    { title: '中标客户', dataIndex: 'winner_name', width: 180, ellipsis: true },
    { title: '成交价', dataIndex: 'deal_price', width: 120, align: 'right' as const, render: (v: string) => money(v) },
    { title: '成交数量', dataIndex: 'deal_qty', width: 120, align: 'right' as const },
    { title: '成交合同', dataIndex: 'contract_no', width: 170, ellipsis: true },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => tag(
        { pending: { label: '待授标', color: 'orange' }, awarded: { label: '已授标', color: 'green' }, forfeited: { label: '已违约', color: 'red' }, cancelled: { label: '已取消', color: 'default' } },
        v, row.status_display,
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear placeholder="搜索编号/名称" style={{ width: 220 }}
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={(v) => loadList(1, filter, v)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 140 }}
          options={Object.entries(AUCTION_STATUS).map(([value, item]) => ({ value, label: item.label }))}
          onChange={(v) => { const next = { ...filter, status: v }; setFilter(next); loadList(1, next); }}
        />
        <Select
          allowClear placeholder="竞价方式" style={{ width: 140 }}
          options={[{ value: 'english', label: '英式增价' }, { value: 'sealed', label: '密封报价' }]}
          onChange={(v) => { const next = { ...filter, mode: v }; setFilter(next); loadList(1, next); }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadList(page)}>刷新</Button>
        <Permission required="trade:auction:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建场次</Button>
        </Permission>
      </Space>

      <Table
        rowKey="id"
        size="small"
        loading={loading}
        columns={columns}
        dataSource={rows}
        scroll={{ x: 1300 }}
        pagination={{
          current: page, pageSize: 20, total: count, showSizeChanger: false,
          onChange: (p) => loadList(p),
        }}
      />

      <Modal
        title="新建竞拍场次" open={createOpen} width={980}
        onCancel={() => setCreateOpen(false)} onOk={submitCreate} okText="创建"
        destroyOnClose
      >
        <Form form={createForm} layout="vertical">
          <Space wrap>
            <Form.Item name="title" label="场次名称" rules={[{ required: true }]} style={{ width: 260 }}>
              <Input />
            </Form.Item>
            <Form.Item name="mode" label="竞价方式" style={{ width: 150 }}>
              <Select options={[{ value: 'english', label: '英式增价' }, { value: 'sealed', label: '密封报价' }]} />
            </Form.Item>
            <Form.Item name="currency_id" label="币种" rules={[{ required: true }]} style={{ width: 150 }}>
              <Select options={currencyOptions} showSearch optionFilterProp="label" />
            </Form.Item>
            <Form.Item name="deposit_ratio" label="保证金比例(%)" style={{ width: 140 }}>
              <InputNumber min={0} max={100} precision={2} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Space wrap>
            <Form.Item name="start_at" label="开始时间" rules={[{ required: true }]} style={{ width: 230 }}>
              <DatePicker showTime style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="end_at" label="截止时间" rules={[{ required: true }]} style={{ width: 230 }}>
              <DatePicker showTime style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="extension_window_minutes" label="延时窗口(分钟)" style={{ width: 150 }}>
              <InputNumber min={0} precision={0} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="extension_minutes" label="顺延(分钟)" style={{ width: 130 }}>
              <InputNumber min={0} precision={0} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input.TextArea rows={2} /></Form.Item>

          <Form.List name="lots">
            {(fields, { add, remove }) => (
              <div>
                <Space style={{ marginBottom: 8 }}>
                  <strong>竞拍标的</strong>
                  <Button size="small" icon={<PlusOutlined />} onClick={() => add({ min_increment: 1, buy_now_price: 0, reserve_price: 0, deposit_amount: 0 })}>添加标的</Button>
                </Space>
                {fields.map((field) => (
                  <Space key={field.key} wrap align="start" style={{ marginBottom: 8 }}>
                    <Form.Item name={[field.name, 'sku_id']} label="物料" rules={[{ required: true }]} style={{ width: 220 }}>
                      <Select options={skuOptions} showSearch optionFilterProp="label" />
                    </Form.Item>
                    <Form.Item name={[field.name, 'qty']} label="数量" rules={[{ required: true }]} style={{ width: 110 }}>
                      <InputNumber min={0.0001} precision={4} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'uom_id']} label="单位" style={{ width: 110 }}>
                      <Select options={uomOptions} allowClear showSearch optionFilterProp="label" />
                    </Form.Item>
                    <Form.Item name={[field.name, 'start_price']} label="起拍价" rules={[{ required: true }]} style={{ width: 110 }}>
                      <InputNumber min={0.000001} precision={6} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'min_increment']} label="最小加价" style={{ width: 110 }}>
                      <InputNumber min={0} precision={6} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'buy_now_price']} label="一口价" style={{ width: 110 }}>
                      <InputNumber min={0} precision={6} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'reserve_price']} label="保留价" style={{ width: 110 }}>
                      <InputNumber min={0} precision={6} style={{ width: '100%' }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'deposit_amount']} label="保证金覆盖" style={{ width: 120 }}>
                      <InputNumber min={0} precision={4} style={{ width: '100%' }} />
                    </Form.Item>
                    <Button size="small" danger onClick={() => remove(field.name)} style={{ marginTop: 28 }}>删除</Button>
                  </Space>
                ))}
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `${detail.code} ${detail.title}` : '竞拍详情'}
        open={detailOpen} width={1080} onClose={() => setDetailOpen(false)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={3} bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">{tag(AUCTION_STATUS, detail.status, detail.status_display)}</Descriptions.Item>
              <Descriptions.Item label="方式">{detail.mode_display}</Descriptions.Item>
              <Descriptions.Item label="币种">{detail.currency_code}</Descriptions.Item>
              <Descriptions.Item label="开始时间">{detail.start_at?.slice(0, 16).replace('T', ' ')}</Descriptions.Item>
              <Descriptions.Item label="截止时间">{detail.end_at?.slice(0, 16).replace('T', ' ')}</Descriptions.Item>
              <Descriptions.Item label="保证金比例">{detail.deposit_ratio}%</Descriptions.Item>
              <Descriptions.Item label="延时窗口">{detail.extension_window_minutes} 分钟</Descriptions.Item>
              <Descriptions.Item label="顺延">{detail.extension_minutes} 分钟</Descriptions.Item>
              <Descriptions.Item label="备注">{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            <Space style={{ marginBottom: 12 }} wrap>
              <Permission required="trade:auction:manage">
                {detail.status === 'draft' && (
                  <>
                    <Popconfirm title="确认发布场次？" onConfirm={() => runAction('publish', '发布')}>
                      <Button type="primary" icon={<SendOutlined />}>发布</Button>
                    </Popconfirm>
                    <Button icon={<PlusOutlined />} onClick={openLot}>添加标的</Button>
                  </>
                )}
                {detail.status === 'published' && (
                  <Button type="primary" icon={<SendOutlined />} onClick={() => runAction('start', '开始竞价')}>开始竞价</Button>
                )}
                {(detail.status === 'published' || detail.status === 'bidding') && (
                  <Popconfirm title="截止后将按最高有效报价成交，确认截标？" onConfirm={() => runAction('close', '截标')}>
                    <Button icon={<TrophyOutlined />}>截标</Button>
                  </Popconfirm>
                )}
                {['draft', 'published', 'bidding'].includes(detail.status) && (
                  <Popconfirm title="确认取消场次并退还已缴保证金？" onConfirm={() => runAction('cancel', '取消')}>
                    <Button danger>取消场次</Button>
                  </Popconfirm>
                )}
              </Permission>
              <Permission required="trade:auction:award">
                {detail.status === 'closed' && (
                  <Button type="primary" icon={<TrophyOutlined />} onClick={() => runAction('award', '授标')}>授标并生成合同</Button>
                )}
              </Permission>
            </Space>

            <Table
              rowKey="id" size="small" title={() => '竞拍标的'}
              columns={lotColumns} dataSource={detail.lots || []}
              pagination={false} scroll={{ x: 900 }} style={{ marginBottom: 20 }}
            />

            <Space style={{ marginBottom: 8 }}>
              <strong>竞拍保证金</strong>
              <Permission required="trade:auction:bid">
                <Button size="small" icon={<PlusOutlined />} disabled={!['published', 'bidding'].includes(detail.status)} onClick={() => {
                  depositForm.resetFields();
                  depositForm.setFieldsValue({ lot_id: (detail.lots || [])[0]?.id });
                  setDepositOpen(true);
                }}>登记保证金</Button>
              </Permission>
            </Space>
            <Table
              rowKey="id" size="small" columns={depositColumns}
              dataSource={detail.auction_deposits || []}
              pagination={false} scroll={{ x: 900 }} style={{ marginBottom: 20 }}
            />

            <Table
              rowKey="id" size="small" title={() => '成交结果'}
              columns={resultColumns} dataSource={results}
              pagination={false} scroll={{ x: 700 }}
            />
          </>
        )}
      </Drawer>

      <Modal title="出价" open={bidOpen} onCancel={() => setBidOpen(false)} onOk={submitBid} okText="提交报价" destroyOnClose>
        <Form form={bidForm} layout="vertical">
          <Form.Item name="partner_id" label="客户" rules={[{ required: true }]}>
            <Select options={partnerOptions} showSearch optionFilterProp="label" />
          </Form.Item>
          <Space>
            <Form.Item name="price" label="报价" rules={[{ required: true }]}>
              <InputNumber min={0.000001} precision={6} style={{ width: 200 }} />
            </Form.Item>
            <Form.Item name="qty" label="数量（整标）">
              <InputNumber disabled style={{ width: 160 }} />
            </Form.Item>
          </Space>
          {bidLot && (
            <div style={{ color: '#888' }}>
              标的 {bidLot.line_no}：起拍价 {money(bidLot.start_price)}，最小加价 {money(bidLot.min_increment)}，
              保证金 {money(bidLot.deposit_due)}（需先缴纳后出价）
            </div>
          )}
        </Form>
      </Modal>

      <Modal title="登记保证金" open={depositOpen} onCancel={() => setDepositOpen(false)} onOk={submitDeposit} okText="登记" destroyOnClose>
        <Form form={depositForm} layout="vertical">
          <Form.Item name="lot_id" label="标的" rules={[{ required: true }]}>
            <Select options={(detail?.lots || []).map((lot: any) => ({
              value: lot.id, label: `标的 ${lot.line_no} ${lot.sku_name || ''}`,
            }))} />
          </Form.Item>
          <Form.Item name="partner_id" label="客户" rules={[{ required: true }]}>
            <Select options={partnerOptions} showSearch optionFilterProp="label" />
          </Form.Item>
          <Form.Item name="amount" label="金额（留空按比例自动计算）">
            <InputNumber min={0.0001} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="添加标的" open={lotOpen} onCancel={() => setLotOpen(false)} onOk={submitLot} okText="添加" destroyOnClose>
        <Form form={lotForm} layout="vertical">
          <Form.Item name="sku_id" label="物料" rules={[{ required: true }]}>
            <Select options={skuOptions} showSearch optionFilterProp="label" />
          </Form.Item>
          <Space wrap>
            <Form.Item name="qty" label="数量" rules={[{ required: true }]}>
              <InputNumber min={0.0001} precision={4} style={{ width: 130 }} />
            </Form.Item>
            <Form.Item name="uom_id" label="单位">
              <Select options={uomOptions} allowClear showSearch optionFilterProp="label" style={{ width: 140 }} />
            </Form.Item>
            <Form.Item name="start_price" label="起拍价" rules={[{ required: true }]}>
              <InputNumber min={0.000001} precision={6} style={{ width: 130 }} />
            </Form.Item>
          </Space>
          <Space wrap>
            <Form.Item name="min_increment" label="最小加价">
              <InputNumber min={0} precision={6} style={{ width: 130 }} />
            </Form.Item>
            <Form.Item name="buy_now_price" label="一口价">
              <InputNumber min={0} precision={6} style={{ width: 130 }} />
            </Form.Item>
            <Form.Item name="reserve_price" label="保留价">
              <InputNumber min={0} precision={6} style={{ width: 130 }} />
            </Form.Item>
            <Form.Item name="deposit_amount" label="保证金覆盖">
              <InputNumber min={0} precision={4} style={{ width: 130 }} />
            </Form.Item>
          </Space>
        </Form>
      </Modal>
    </div>
  );
};

export default AuctionManagement;