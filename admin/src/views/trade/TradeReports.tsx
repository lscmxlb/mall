// M6-5 大宗经营报表：执行进度 / 过磅差异 / 质量扣罚 / 运费与毛利 / 库存与在途
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Card, DatePicker, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { Dayjs } from 'dayjs';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

type ReportKind = 'execution' | 'weigh' | 'quality' | 'freight' | 'inventory';

const { RangePicker } = DatePicker;

const signed = (v: any) => (
  <span style={{ color: Number(v) < 0 ? '#cf1322' : Number(v) > 0 ? '#3f8600' : undefined }}>
    {money(v)}
  </span>
);

const TradeReports: React.FC = () => {
  const [kind, setKind] = useState<ReportKind>('execution');
  const [contracts, setContracts] = useState<any[]>([]);
  const [contractId, setContractId] = useState<number | undefined>();
  const [range, setRange] = useState<[Dayjs, Dayjs] | null>(null);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<any>({ count: 0, totals: {}, results: [] });

  const contractOptions = useMemo(
    () => contracts.map((c: any) => ({
      value: c.id, label: `${c.doc_no} ${c.partner_name || ''}`,
    })),
    [contracts],
  );

  const loadContracts = async () => {
    try {
      const res = await tradeApi.contracts({ page_size: 200 });
      setContracts(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载合同失败');
    }
  };

  const loadReport = async (
    nextKind: ReportKind = kind,
    nextContract: number | undefined = contractId,
    nextRange: [Dayjs, Dayjs] | null = range,
  ) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { limit: 500 };
      if (nextContract && nextKind !== 'execution' && nextKind !== 'inventory') {
        params.contract_id = nextContract;
      }
      if (nextRange && nextKind !== 'inventory') {
        params.date_from = nextRange[0].format('YYYY-MM-DD');
        params.date_to = nextRange[1].format('YYYY-MM-DD');
      }
      const res = await tradeApi.tradeReport(nextKind, params);
      setData(res.data || { count: 0, totals: {}, results: [] });
    } catch (e: any) {
      message.error(e?.message || '加载报表失败');
      setData({ count: 0, totals: {}, results: [] });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadContracts();
    loadReport('execution', undefined, null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const switchKind = (next: string) => {
    const nextKind = next as ReportKind;
    setKind(nextKind);
    setContractId(undefined);
    setRange(null);
    loadReport(nextKind, undefined, null);
  };

  const executionColumns = [
    { title: '合同', dataIndex: 'doc_no', width: 150 },
    { title: '类型', dataIndex: 'contract_type_display', width: 100 },
    { title: '客户', dataIndex: 'partner_name', width: 160, ellipsis: true },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => <Tag>{row.status_display || v}</Tag>,
    },
    { title: '签订日期', dataIndex: 'sign_date', width: 110 },
    {
      title: '合同量', dataIndex: 'total_qty', width: 130, align: 'right' as const,
      render: (v: string, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    {
      title: '计划量', dataIndex: 'planned_qty', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '实提量', dataIndex: 'delivered_qty', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '执行率', dataIndex: 'execution_pct', width: 90, align: 'right' as const,
      render: (v: number) => `${v ?? 0}%`,
    },
    {
      title: '结算额', dataIndex: 'settled_amount', width: 140, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '长协预警', dataIndex: 'behind', width: 100,
      render: (v: boolean, row: any) => (
        row.months_total
          ? (v ? <Tag color="red">滞后</Tag> : <Tag color="green">正常</Tag>)
          : '-'
      ),
    },
  ];

  const weighColumns = [
    { title: '提货单', dataIndex: 'doc_no', width: 150 },
    { title: '日期', dataIndex: 'doc_date', width: 110 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '物料', dataIndex: 'sku_code', width: 110 },
    {
      title: '计划量', dataIndex: 'planned_qty', width: 120, align: 'right' as const,
      render: (v: string, row: any) => `${money(v)} ${row.uom_symbol || ''}`,
    },
    {
      title: '实提量', dataIndex: 'actual_qty', width: 120, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '磅单净重', dataIndex: 'net_weight', width: 120, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '差异', dataIndex: 'variance_qty', width: 120, align: 'right' as const,
      render: signed,
    },
    {
      title: '差异率', dataIndex: 'variance_pct', width: 90, align: 'right' as const,
      render: (v: number) => `${v ?? 0}%`,
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => <Tag>{row.status_display || v}</Tag>,
    },
  ];

  const qualityColumns = [
    { title: '质检单', dataIndex: 'inspection_no', width: 150 },
    { title: '日期', dataIndex: 'doc_date', width: 110 },
    { title: '提货单', dataIndex: 'delivery_no', width: 150 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '物料', dataIndex: 'sku_code', width: 110 },
    { title: '标准', dataIndex: 'standard_name', width: 160, ellipsis: true },
    {
      title: '结论', dataIndex: 'conclusion', width: 100,
      render: (v: string, row: any) => {
        const color = v === 'reject' ? 'red' : v === 'downgrade' ? 'orange' : 'green';
        return <Tag color={color}>{row.conclusion_display || v}</Tag>;
      },
    },
    {
      title: '调整金额', dataIndex: 'adjust_amount', width: 140,
      align: 'right' as const, render: signed,
    },
  ];

  const freightColumns = [
    { title: '结算单', dataIndex: 'doc_no', width: 150 },
    { title: '日期', dataIndex: 'doc_date', width: 110 },
    { title: '结算期', dataIndex: 'period', width: 100 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '客户', dataIndex: 'partner_name', width: 160, ellipsis: true },
    {
      title: '货款', dataIndex: 'amount', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '质量调整', dataIndex: 'quality_adjust', width: 120,
      align: 'right' as const, render: signed,
    },
    {
      title: '运费调整', dataIndex: 'freight_adjust', width: 120,
      align: 'right' as const, render: signed,
    },
    {
      title: '其他调整', dataIndex: 'other_adjust', width: 110,
      align: 'right' as const, render: (v: string) => money(v),
    },
    {
      title: '最终金额', dataIndex: 'final_amount', width: 140,
      align: 'right' as const,
      render: (v: string) => <strong>{money(v)}</strong>,
    },
    {
      title: '运费成本', dataIndex: 'freight_cost', width: 120,
      align: 'right' as const, render: (v: string) => money(v),
    },
    {
      title: '净额', dataIndex: 'net_amount', width: 140,
      align: 'right' as const, render: signed,
    },
  ];

  const stockColumns = [
    { title: '物料编码', dataIndex: 'sku_code', width: 130 },
    { title: '物料名称', dataIndex: 'sku_name', width: 200, ellipsis: true },
    {
      title: '现存量', dataIndex: 'quantity', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '锁定量', dataIndex: 'locked_qty', width: 120, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '可用量', dataIndex: 'available_qty', width: 130, align: 'right' as const,
      render: (v: string) => money(v),
    },
  ];

  const inTransitColumns = [
    { title: '派车单', dataIndex: 'doc_no', width: 150 },
    { title: '提货单', dataIndex: 'delivery_no', width: 150 },
    { title: '合同', dataIndex: 'contract_no', width: 150 },
    { title: '物料', dataIndex: 'sku_code', width: 110 },
    { title: '车牌', dataIndex: 'plate_no', width: 100 },
    {
      title: '数量', dataIndex: 'qty', width: 120, align: 'right' as const,
      render: (v: string) => money(v),
    },
    {
      title: '运费', dataIndex: 'freight_amount', width: 120,
      align: 'right' as const, render: (v: string) => money(v),
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string, row: any) => <Tag>{row.status_display || v}</Tag>,
    },
  ];

  const totals = data.totals || {};
  const totalCards = () => {
    const items: Array<{ label: string; value: any }> = [];
    if (kind === 'execution') {
      items.push(
        { label: '合同量', value: money(totals.total_qty) },
        { label: '计划量', value: money(totals.planned_qty) },
        { label: '实提量', value: money(totals.delivered_qty) },
        { label: '结算额', value: money(totals.settled_amount) },
        { label: '滞后合同', value: totals.behind_count ?? 0 },
      );
    } else if (kind === 'weigh') {
      items.push(
        { label: '计划量', value: money(totals.planned_qty) },
        { label: '实提量', value: money(totals.actual_qty) },
        { label: '磅单净重', value: money(totals.net_weight) },
      );
    } else if (kind === 'quality') {
      items.push(
        { label: '质量调整合计', value: money(totals.adjust_amount) },
        { label: '罚扣单数', value: totals.penalty_count ?? 0 },
      );
    } else if (kind === 'freight') {
      items.push(
        { label: '结算最终金额', value: money(totals.final_amount) },
        { label: '运费成本', value: money(totals.freight_cost) },
        { label: '净额', value: money(totals.net_amount) },
      );
    } else if (kind === 'inventory') {
      items.push(
        { label: '库存总量', value: money(totals.stock_qty) },
        { label: '可用量', value: money(totals.available_qty) },
        { label: '在途单数', value: totals.in_transit_count ?? 0 },
      );
    }
    return (
      <Space size={24} wrap style={{ marginBottom: 12 }}>
        {items.map((item) => (
          <span key={item.label} style={{ fontSize: 13 }}>
            <span style={{ color: '#8c8c8c' }}>{item.label}：</span>
            <strong>{item.value}</strong>
          </span>
        ))}
      </Space>
    );
  };

  const table = (columns: any[], rows: any[], scrollX = 1600) => (
    <Table
      rowKey={(row: any) => row.contract_id || row.delivery_order_id
        || row.inspection_id || row.settlement_id || row.sku_id || row.transport_id}
      loading={loading}
      columns={columns}
      dataSource={rows}
      size="small"
      scroll={{ x: scrollX }}
      pagination={{ pageSize: 20, showTotal: (t) => `共 ${t} 条` }}
    />
  );

  const content = () => {
    if (kind === 'execution') return table(executionColumns, data.results || [], 1500);
    if (kind === 'weigh') return table(weighColumns, data.results || [], 1300);
    if (kind === 'quality') return table(qualityColumns, data.results || [], 1200);
    if (kind === 'freight') return table(freightColumns, data.results || [], 1600);
    return (
      <>
        <h4 style={{ margin: '4px 0 8px' }}>库存概览</h4>
        {table(stockColumns, data.stock || [], 750)}
        <h4 style={{ margin: '16px 0 8px' }}>在途运输</h4>
        {table(inTransitColumns, data.in_transit || [], 1100)}
      </>
    );
  };

  return (
    <Card
      title="大宗经营报表"
      extra={(
        <Space wrap>
          {kind !== 'execution' && kind !== 'inventory' && (
            <Select
              allowClear showSearch optionFilterProp="label" placeholder="合同"
              style={{ width: 220 }} value={contractId}
              options={contractOptions}
              onChange={(value) => {
                setContractId(value);
                loadReport(kind, value, range);
              }}
            />
          )}
          {kind !== 'inventory' && (
            <RangePicker
              value={range}
              onChange={(value) => {
                const next = value && value[0] && value[1]
                  ? [value[0], value[1]] as [Dayjs, Dayjs] : null;
                setRange(next);
                loadReport(kind, contractId, next);
              }}
            />
          )}
          <Button icon={<ReloadOutlined />} onClick={() => loadReport()}>刷新</Button>
        </Space>
      )}
    >
      <Tabs
        activeKey={kind}
        onChange={switchKind}
        items={[
          { key: 'execution', label: '执行进度' },
          { key: 'weigh', label: '过磅差异' },
          { key: 'quality', label: '质量扣罚' },
          { key: 'freight', label: '运费与毛利' },
          { key: 'inventory', label: '库存与在途' },
        ]}
      />
      {totalCards()}
      {content()}
    </Card>
  );
};

export default TradeReports;
