import React, { useEffect, useMemo, useState } from 'react';
import dayjs from 'dayjs';
import {
  Alert, Button, Card, DatePicker, Input, Radio, Select, Space, Statistic, Table, Tabs, Tag, message,
} from 'antd';
import { BarChartOutlined, DownloadOutlined, ReloadOutlined } from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { accountingApi, agingApi } from '../../services/api';

const YEARS = [2024, 2025, 2026, 2027, 2028];
const MONTHS = Array.from({ length: 12 }, (_, i) => ({ label: `${i + 1} 月`, value: i + 1 }));

const money = (value: any) => `¥${Number(value || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2 })}`;

const downloadCsv = (filename: string, headers: string[], rows: (string | number | null | undefined)[][]) => {
  const csv = [headers, ...rows]
    .map((row) => row.map((cell) => `"${String(cell ?? '').replace(/"/g, '""')}"`).join(','))
    .join('\n');
  const blob = new Blob([`\ufeff${csv}`], { type: 'text/csv;charset=utf-8' });
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
};

const FinancialReports: React.FC = () => {
  const [tab, setTab] = useState('trial');
  const [year, setYear] = useState(dayjs().year());
  const [periodNo, setPeriodNo] = useState<number | undefined>(undefined);
  const [asOf, setAsOf] = useState(dayjs());
  const [direction, setDirection] = useState<'receivable' | 'payable'>('receivable');
  const [schemas, setSchemas] = useState<any[]>([]);
  const [schemaId, setSchemaId] = useState<number | undefined>(undefined);
  const [loading, setLoading] = useState(false);
  const [trial, setTrial] = useState<any>(null);
  const [sheet, setSheet] = useState<any>(null);
  const [income, setIncome] = useState<any>(null);
  const [aging, setAging] = useState<any>(null);
  const [cashFlow, setCashFlow] = useState<any>(null);
  const [cfItems, setCfItems] = useState<any[]>([]);
  const [cfMappings, setCfMappings] = useState<any[]>([]);
  const [cfEdits, setCfEdits] = useState<Record<number, { debit_item: number | null; credit_item: number | null }>>({});
  const [cfSearch, setCfSearch] = useState('');
  const [cfLoading, setCfLoading] = useState(false);

  const rangeParams = useMemo(() => {
    const base: Record<string, any> = periodNo ? { year, period_no: periodNo } : { year };
    if (schemaId) base.schema = schemaId;
    return base;
  }, [year, periodNo, schemaId]);

  const schemaOptions = useMemo(
    () => schemas.map((row) => ({
      label: `${row.name}${row.purpose && row.purpose !== 'primary'
        ? `（${row.purpose === 'tax' ? '税务' : row.purpose === 'management' ? '管理' : row.purpose}账套）`
        : ''}`,
      value: row.id,
    })),
    [schemas],
  );

  const currentSchema = useMemo(
    () => schemas.find((row) => row.id === schemaId) || null,
    [schemas, schemaId],
  );

  useEffect(() => {
    (async () => {
      try {
        const res: any = await accountingApi.schemas({ is_active: 'true' });
        const list = res.data?.results || [];
        setSchemas(list);
        const primary = list.find((row: any) => row.is_default) || list[0];
        if (primary) setSchemaId(primary.id);
      } catch {
        message.error('获取账套列表失败');
      }
    })();
  }, []);

  const fetchTrial = async () => {
    setLoading(true);
    try {
      const res: any = await accountingApi.trialBalance(rangeParams);
      setTrial(res.data);
    } catch (e: any) {
      message.error(e.message || '获取试算平衡表失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchSheet = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = periodNo
        ? { ...rangeParams }
        : { as_of: asOf.format('YYYY-MM-DD') };
      if (schemaId) params.schema = schemaId;
      const res: any = await accountingApi.balanceSheet(params);
      setSheet(res.data);
    } catch (e: any) {
      message.error(e.message || '获取资产负债表失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchIncome = async () => {
    setLoading(true);
    try {
      const res: any = await accountingApi.incomeStatement(rangeParams);
      setIncome(res.data);
    } catch (e: any) {
      message.error(e.message || '获取利润表失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchAging = async () => {
    setLoading(true);
    try {
      const res: any = await agingApi.report({
        direction, as_of: asOf.format('YYYY-MM-DD'),
      });
      setAging(res.data);
    } catch (e: any) {
      message.error(e.message || '获取账龄分析失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchCashFlow = async () => {
    setLoading(true);
    try {
      const res: any = await accountingApi.cashFlow(rangeParams);
      setCashFlow(res.data);
    } catch (e: any) {
      message.error(e.message || '获取现金流量表失败');
    } finally {
      setLoading(false);
    }
  };

  const loadCfMapping = async (search = cfSearch) => {
    setCfLoading(true);
    try {
      const [itemsRes, mapRes]: any[] = await Promise.all([
        accountingApi.cashFlowItems(),
        accountingApi.cashFlowMappings(search ? { q: search } : undefined),
      ]);
      setCfItems(itemsRes.data?.results || []);
      setCfMappings(mapRes.data?.results || []);
      setCfEdits({});
    } catch (e: any) {
      message.error(e.message || '获取现金流映射失败');
    } finally {
      setCfLoading(false);
    }
  };

  const setCfEdit = (accountId: number, key: 'debit_item' | 'credit_item', value: number | null) => {
    setCfEdits((prev) => {
      const row = cfMappings.find((r) => r.account_id === accountId) || {};
      const base = prev[accountId] || {
        debit_item: row.debit_item ?? null,
        credit_item: row.credit_item ?? null,
      };
      return { ...prev, [accountId]: { ...base, [key]: value ?? null } };
    });
  };

  const saveCfMapping = async () => {
    const items = Object.entries(cfEdits).map(([accountId, edit]) => ({
      account_id: Number(accountId),
      debit_item: edit.debit_item || null,
      credit_item: edit.credit_item || null,
    }));
    if (!items.length) {
      message.info('没有需要保存的修改');
      return;
    }
    try {
      const res: any = await accountingApi.saveCashFlowMappings(items);
      message.success(`已保存 ${res.data?.updated ?? items.length} 个科目的映射`);
      await loadCfMapping();
    } catch (e: any) {
      message.error(e.message || '保存现金流映射失败');
    }
  };

  const exportCashFlow = () => {
    const rows: (string | number)[][] = [];
    (cashFlow?.direct?.activities || []).forEach((activity: any) => {
      (activity.items || []).forEach((item: any) => {
        rows.push([activity.name, item.code, item.name, item.direction_display, item.amount]);
      });
      rows.push([activity.name, '', '小计（净额）', '', activity.net]);
    });
    rows.push(['现金净增加额', '', '', '', cashFlow?.direct?.net_change ?? '0.00']);
    rows.push(['期初现金余额', '', '', '', cashFlow?.reconciliation?.opening_cash ?? '0.00']);
    rows.push(['期末现金余额', '', '', '', cashFlow?.reconciliation?.closing_cash ?? '0.00']);
    downloadCsv(
      `现金流量表-${cashFlow?.date_from || year}-${cashFlow?.date_to || ''}.csv`,
      ['活动类别', '项目编码', '项目', '方向', '金额'],
      rows,
    );
  };

  const refresh = () => {
    if (tab === 'trial') fetchTrial();
    else if (tab === 'sheet') fetchSheet();
    else if (tab === 'income') fetchIncome();
    else if (tab === 'cashflow') fetchCashFlow();
    else if (tab === 'cfmap') loadCfMapping();
    else fetchAging();
  };

  useEffect(() => {
    refresh();
  }, [tab, year, periodNo, asOf, direction, schemaId]);

  const balanceTag = (balanced?: boolean) => (
    balanced
      ? <Tag color="green">试算平衡</Tag>
      : <Tag color="red">试算不平衡</Tag>
  );

  const trialColumns = [
    { title: '科目编码', dataIndex: 'code', width: 110 },
    { title: '科目名称', dataIndex: 'name' },
    { title: '类别', dataIndex: 'account_type_display', width: 90 },
    { title: '期初借方', dataIndex: 'opening_debit', align: 'right' as const, render: money },
    { title: '期初贷方', dataIndex: 'opening_credit', align: 'right' as const, render: money },
    { title: '本期借方', dataIndex: 'period_debit', align: 'right' as const, render: money },
    { title: '本期贷方', dataIndex: 'period_credit', align: 'right' as const, render: money },
    { title: '期末借方', dataIndex: 'closing_debit', align: 'right' as const, render: money },
    { title: '期末贷方', dataIndex: 'closing_credit', align: 'right' as const, render: money },
  ];

  const sectionColumns = [
    { title: '科目编码', dataIndex: 'code', width: 110 },
    { title: '项目', dataIndex: 'name' },
    { title: '金额', dataIndex: 'amount', align: 'right' as const, render: money },
  ];

  const bucketColumns = [
    { title: '账龄区间', dataIndex: 'label' },
    { title: '未结金额', dataIndex: 'amount', align: 'right' as const, render: money },
  ];

  const partnerColumns = [
    { title: '往来单位', dataIndex: 'partner_name' },
    ...(['not_due', 'd1_30', 'd31_60', 'd61_90', 'd90_plus'].map((key) => ({
      title: aging?.buckets?.find((b: any) => b.key === key)?.label || key,
      dataIndex: key,
      align: 'right' as const,
      render: money,
    }))),
    { title: '合计', dataIndex: 'total', align: 'right' as const, render: money },
  ];

  const detailColumns = [
    { title: '单号', dataIndex: 'doc_no', width: 150 },
    { title: '往来单位', dataIndex: 'partner_name' },
    { title: '到期日', dataIndex: 'due_date', width: 110 },
    { title: '逾期天数', dataIndex: 'days_overdue', width: 90, align: 'right' as const },
    { title: '未结金额', dataIndex: 'open_amount', align: 'right' as const, render: money },
  ];

  const cashFlowItemColumns = [
    { title: '项目编码', dataIndex: 'code', width: 110 },
    { title: '项目', dataIndex: 'name' },
    {
      title: '方向',
      dataIndex: 'direction_display',
      width: 90,
      render: (value: string, record: any) => (
        <Tag color={record.direction === 'in' ? 'green' : 'red'}>{value}</Tag>
      ),
    },
    { title: '金额', dataIndex: 'amount', align: 'right' as const, render: money },
  ];

  const indirectRows = cashFlow ? [
    { key: 'net_profit', name: '净利润', amount: cashFlow.indirect?.net_profit, bold: false },
    ...(cashFlow.indirect?.adjustments || []).map((row: any, index: number) => ({
      key: `adj-${index}`, name: row.name, amount: row.amount, indent: true,
    })),
    {
      key: 'operating_net',
      name: '经营活动产生的现金流量净额（间接法）',
      amount: cashFlow.indirect?.operating_net,
      bold: true,
    },
    {
      key: 'direct_operating_net',
      name: '直接法经营活动净额（核对）',
      amount: cashFlow.indirect?.direct_operating_net,
      bold: false,
    },
  ] : [];

  const indirectColumns = [
    {
      title: '项目',
      dataIndex: 'name',
      render: (value: string, record: any) => (
        <span style={{ paddingLeft: record.indent ? 16 : 0, fontWeight: record.bold ? 600 : 400 }}>
          {value}
        </span>
      ),
    },
    {
      title: '金额',
      dataIndex: 'amount',
      align: 'right' as const,
      render: (value: any, record: any) => (
        <span style={{ fontWeight: record.bold ? 600 : 400 }}>{money(value)}</span>
      ),
    },
  ];

  const cfItemOptions = cfItems.map((item) => ({
    label: `${item.code} ${item.name}`,
    value: item.id,
  }));

  const cfMappingColumns = [
    { title: '科目编码', dataIndex: 'code', width: 110 },
    { title: '科目名称', dataIndex: 'name' },
    { title: '类别', dataIndex: 'account_type_display', width: 90 },
    {
      title: '借方项目（现金流入）',
      dataIndex: 'debit_item',
      width: 260,
      render: (_: any, record: any) => (
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          placeholder="未映射"
          style={{ width: '100%' }}
          options={cfItemOptions}
          value={cfEdits[record.account_id] ? cfEdits[record.account_id].debit_item ?? undefined : record.debit_item ?? undefined}
          onChange={(value) => setCfEdit(record.account_id, 'debit_item', value ?? null)}
        />
      ),
    },
    {
      title: '贷方项目（现金流出）',
      dataIndex: 'credit_item',
      width: 260,
      render: (_: any, record: any) => (
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          placeholder="未映射"
          style={{ width: '100%' }}
          options={cfItemOptions}
          value={cfEdits[record.account_id] ? cfEdits[record.account_id].credit_item ?? undefined : record.credit_item ?? undefined}
          onChange={(value) => setCfEdit(record.account_id, 'credit_item', value ?? null)}
        />
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><BarChartOutlined /> 财务报表</h2>
        <Space wrap>
          <Select
            value={schemaId}
            placeholder="全部账套"
            options={schemaOptions}
            onChange={setSchemaId}
            style={{ width: 220 }}
          />
          {currentSchema && currentSchema.purpose !== 'primary' ? (
            <Tag color={currentSchema.purpose === 'tax' ? 'blue' : 'purple'}>
              {currentSchema.purpose === 'tax' ? '税务账套' : '管理账套'}独立数据
            </Tag>
          ) : null}
          <Select
            value={year}
            options={YEARS.map((y) => ({ label: `${y} 年`, value: y }))}
            onChange={setYear}
            style={{ width: 110 }}
          />
          <Select
            allowClear
            placeholder="全年"
            value={periodNo}
            options={MONTHS}
            onChange={setPeriodNo}
            style={{ width: 110 }}
          />
          {tab === 'aging' ? (
            <>
              <Radio.Group value={direction} onChange={(e) => setDirection(e.target.value)}>
                <Radio.Button value="receivable">应收账龄</Radio.Button>
                <Radio.Button value="payable">应付账龄</Radio.Button>
              </Radio.Group>
              <DatePicker value={asOf} onChange={(value) => value && setAsOf(value)} />
            </>
          ) : null}
          {tab === 'sheet' && !periodNo ? (
            <DatePicker value={asOf} onChange={(value) => value && setAsOf(value)} placeholder="截止日" />
          ) : null}
          <Button icon={<ReloadOutlined />} onClick={refresh}>刷新</Button>
        </Space>
      </div>

      <Card>
        <Tabs
          activeKey={tab}
          onChange={setTab}
          items={[
            {
              key: 'trial',
              label: '试算平衡表',
              children: (
                <>
                  <Space style={{ marginBottom: 12 }}>
                    {balanceTag(trial?.balanced)}
                    <span>本期借方 {money(trial?.totals?.period_debit)} / 贷方 {money(trial?.totals?.period_credit)}</span>
                    <Button
                      size="small"
                      icon={<DownloadOutlined />}
                      disabled={!trial?.rows?.length}
                      onClick={() => downloadCsv(
                        `试算平衡表-${year}${periodNo ? `-${periodNo}` : ''}.csv`,
                        ['科目编码', '科目名称', '类别', '期初借方', '期初贷方', '本期借方', '本期贷方', '期末借方', '期末贷方'],
                        (trial?.rows || []).map((row: any) => [
                          row.code, row.name, row.account_type_display,
                          row.opening_debit, row.opening_credit, row.period_debit, row.period_credit,
                          row.closing_debit, row.closing_credit,
                        ]),
                      )}
                    >
                      导出 CSV
                    </Button>
                  </Space>
                  <Table
                    rowKey="account_id"
                    size="small"
                    loading={loading}
                    columns={trialColumns}
                    dataSource={trial?.rows || []}
                    pagination={false}
                    summary={() => (
                      <Table.Summary.Row>
                        <Table.Summary.Cell index={0} colSpan={3}><strong>合计</strong></Table.Summary.Cell>
                        <Table.Summary.Cell index={3} align="right">{money(trial?.totals?.opening_debit)}</Table.Summary.Cell>
                        <Table.Summary.Cell index={4} align="right">{money(trial?.totals?.opening_credit)}</Table.Summary.Cell>
                        <Table.Summary.Cell index={5} align="right">{money(trial?.totals?.period_debit)}</Table.Summary.Cell>
                        <Table.Summary.Cell index={6} align="right">{money(trial?.totals?.period_credit)}</Table.Summary.Cell>
                        <Table.Summary.Cell index={7} align="right">{money(trial?.totals?.closing_debit)}</Table.Summary.Cell>
                        <Table.Summary.Cell index={8} align="right">{money(trial?.totals?.closing_credit)}</Table.Summary.Cell>
                      </Table.Summary.Row>
                    )}
                  />
                </>
              ),
            },
            {
              key: 'sheet',
              label: '资产负债表',
              children: (
                <>
                  <Space style={{ marginBottom: 12 }}>
                    {balanceTag(sheet?.balanced)}
                    <span>会计恒等式差异 {money(sheet?.difference)}</span>
                    <Button
                      size="small"
                      icon={<DownloadOutlined />}
                      onClick={() => downloadCsv(
                        `资产负债表-${sheet?.as_of || ''}.csv`,
                        ['类别', '科目编码', '项目', '金额'],
                        [
                          ...(sheet?.assets || []).map((r: any) => ['资产', r.code, r.name, r.amount]),
                          ...(sheet?.liabilities || []).map((r: any) => ['负债', r.code, r.name, r.amount]),
                          ...(sheet?.equity || []).map((r: any) => ['权益', r.code, r.name, r.amount]),
                        ],
                      )}
                    >
                      导出 CSV
                    </Button>
                  </Space>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 16 }}>
                    <Card size="small"><Statistic title="资产合计" value={sheet?.totals?.assets} prefix="¥" /></Card>
                    <Card size="small"><Statistic title="负债合计" value={sheet?.totals?.liabilities} prefix="¥" /></Card>
                    <Card size="small"><Statistic title="权益合计（含未结转损益）" value={sheet?.totals?.equity} prefix="¥" /></Card>
                  </div>
                  <h4>资产</h4>
                  <Table rowKey={(r: any) => `a-${r.code}`} size="small" columns={sectionColumns} dataSource={sheet?.assets || []} pagination={false} />
                  <h4 style={{ marginTop: 16 }}>负债</h4>
                  <Table rowKey={(r: any) => `l-${r.code}`} size="small" columns={sectionColumns} dataSource={sheet?.liabilities || []} pagination={false} />
                  <h4 style={{ marginTop: 16 }}>所有者权益</h4>
                  <Table rowKey={(r: any) => `e-${r.code}-${r.name}`} size="small" columns={sectionColumns} dataSource={sheet?.equity || []} pagination={false} />
                </>
              ),
            },
            {
              key: 'income',
              label: '利润表',
              children: (
                <>
                  <Space style={{ marginBottom: 12 }}>
                    <Tag color="blue">期间 {income?.date_from || '-'} ~ {income?.date_to || '-'}</Tag>
                    <Button
                      size="small"
                      icon={<DownloadOutlined />}
                      onClick={() => downloadCsv(
                        `利润表-${year}${periodNo ? `-${periodNo}` : ''}.csv`,
                        ['类别', '科目编码', '项目', '金额'],
                        [
                          ...(income?.revenue || []).map((r: any) => ['收入', r.code, r.name, r.amount]),
                          ...(income?.expense || []).map((r: any) => ['费用', r.code, r.name, r.amount]),
                        ],
                      )}
                    >
                      导出 CSV
                    </Button>
                  </Space>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16, marginBottom: 16 }}>
                    <Card size="small"><Statistic title="收入合计" value={income?.totals?.revenue} prefix="¥" /></Card>
                    <Card size="small"><Statistic title="费用合计" value={income?.totals?.expense} prefix="¥" /></Card>
                    <Card size="small"><Statistic title="净利润" value={income?.totals?.net_profit} prefix="¥" /></Card>
                  </div>
                  <h4>收入</h4>
                  <Table rowKey={(r: any) => `r-${r.code}`} size="small" columns={sectionColumns} dataSource={income?.revenue || []} pagination={false} />
                  <h4 style={{ marginTop: 16 }}>费用</h4>
                  <Table rowKey={(r: any) => `x-${r.code}`} size="small" columns={sectionColumns} dataSource={income?.expense || []} pagination={false} />
                </>
              ),
            },
            {
              key: 'aging',
              label: '账龄分析',
              children: (
                <>
                  <Alert
                    type="info"
                    showIcon
                    style={{ marginBottom: 12 }}
                    message={`${aging?.direction_label || ''}账龄截止 ${aging?.as_of || ''}，未结 ${aging?.count || 0} 单，合计 ${money(aging?.total)}`}
                  />
                  <Table
                    rowKey="key"
                    size="small"
                    columns={bucketColumns}
                    dataSource={aging?.buckets || []}
                    pagination={false}
                    style={{ marginBottom: 16 }}
                  />
                  <h4>按往来单位</h4>
                  <Table rowKey="partner_id" size="small" columns={partnerColumns} dataSource={aging?.partners || []} pagination={false} />
                  <h4 style={{ marginTop: 16 }}>明细</h4>
                  <Table rowKey="doc_id" size="small" columns={detailColumns} dataSource={aging?.details || []} pagination={{ pageSize: 20 }} />
                </>
              ),
            },
            {
              key: 'cashflow',
              label: '现金流量表',
              children: (
                <>
                  <Space style={{ marginBottom: 12 }} wrap>
                    <Tag color="blue">期间 {cashFlow?.date_from || '-'} ~ {cashFlow?.date_to || '-'}</Tag>
                    {cashFlow?.reconciliation?.balanced
                      ? <Tag color="green">现金勾稽一致</Tag>
                      : <Tag color="red">现金勾稽差异 {money(cashFlow?.reconciliation?.difference)}</Tag>}
                    {cashFlow?.indirect?.matched
                      ? <Tag color="green">间接法与直接法一致</Tag>
                      : <Tag color="orange">间接法差异</Tag>}
                    <Button
                      size="small"
                      icon={<DownloadOutlined />}
                      disabled={!cashFlow}
                      onClick={exportCashFlow}
                    >
                      导出 CSV
                    </Button>
                  </Space>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 16 }}>
                    <Card size="small"><Statistic title="期初现金余额" value={Number(cashFlow?.reconciliation?.opening_cash || 0)} prefix="¥" precision={2} /></Card>
                    <Card size="small"><Statistic title="期末现金余额" value={Number(cashFlow?.reconciliation?.closing_cash || 0)} prefix="¥" precision={2} /></Card>
                    <Card size="small"><Statistic title="现金净增加额" value={Number(cashFlow?.reconciliation?.cash_delta || 0)} prefix="¥" precision={2} /></Card>
                    <Card size="small"><Statistic title="直接法现金净流量" value={Number(cashFlow?.direct?.net_change || 0)} prefix="¥" precision={2} /></Card>
                  </div>
                  {(cashFlow?.direct?.activities || []).map((activity: any) => (
                    <Card
                      key={activity.code}
                      size="small"
                      style={{ marginBottom: 16 }}
                      title={(
                        <Space wrap>
                          <span>{activity.name}</span>
                          <Tag color="green">流入 {money(activity.inflow)}</Tag>
                          <Tag color="red">流出 {money(activity.outflow)}</Tag>
                          <Tag color="blue">净额 {money(activity.net)}</Tag>
                        </Space>
                      )}
                    >
                      <Table
                        rowKey="code"
                        size="small"
                        columns={cashFlowItemColumns}
                        dataSource={activity.items || []}
                        loading={loading}
                        pagination={false}
                        locale={{ emptyText: '本期间无该类现金流' }}
                        summary={() => (
                          <Table.Summary.Row>
                            <Table.Summary.Cell index={0} colSpan={3}><strong>{activity.name}净额</strong></Table.Summary.Cell>
                            <Table.Summary.Cell index={3} align="right"><strong>{money(activity.net)}</strong></Table.Summary.Cell>
                          </Table.Summary.Row>
                        )}
                      />
                    </Card>
                  ))}
                  <h4>补充资料：间接法</h4>
                  <Table
                    rowKey="key"
                    size="small"
                    columns={indirectColumns}
                    dataSource={indirectRows}
                    pagination={false}
                    style={{ marginTop: 8 }}
                  />
                  <Alert
                    type="info"
                    showIcon
                    style={{ marginTop: 12 }}
                    message="说明"
                    description="直接法按已过账凭证归类：借方发生额归入现金流入项目、贷方发生额归入现金流出项目，现金科目内部互转自动抵消。间接法从净利润出发调整折旧、投资收益与经营性资产负债变动，用于交叉核对经营活动净额。"
                  />
                </>
              ),
            },
            {
              key: 'cfmap',
              label: '现金流项目映射',
              children: (
                <>
                  <Space style={{ marginBottom: 12 }} wrap>
                    <Input.Search
                      allowClear
                      placeholder="科目编码/名称"
                      style={{ width: 240 }}
                      value={cfSearch}
                      onChange={(e) => setCfSearch(e.target.value)}
                      onSearch={(value) => loadCfMapping(value.trim())}
                    />
                    <Button icon={<ReloadOutlined />} onClick={() => loadCfMapping()}>刷新</Button>
                    <Permission required="accounting:schema:update">
                      <Button
                        type="primary"
                        disabled={!Object.keys(cfEdits).length}
                        onClick={saveCfMapping}
                      >
                        保存修改（{Object.keys(cfEdits).length}）
                      </Button>
                    </Permission>
                    <span style={{ color: '#999' }}>
                      借方发生额归入“现金流入”、贷方发生额归入“现金流出”；未映射科目按科目类别兜底归类。
                    </span>
                  </Space>
                  <Table
                    rowKey="account_id"
                    size="small"
                    loading={cfLoading}
                    columns={cfMappingColumns}
                    dataSource={cfMappings}
                    pagination={{ pageSize: 30, showSizeChanger: true }}
                  />
                </>
              ),
            },
          ]}
        />
      </Card>
    </div>
  );
};

export default FinancialReports;
