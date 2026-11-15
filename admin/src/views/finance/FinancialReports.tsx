import React, { useEffect, useMemo, useState } from 'react';
import dayjs from 'dayjs';
import {
  Alert, Button, Card, DatePicker, Radio, Select, Space, Statistic, Table, Tabs, Tag, message,
} from 'antd';
import { BarChartOutlined, DownloadOutlined, ReloadOutlined } from '@ant-design/icons';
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
  const [loading, setLoading] = useState(false);
  const [trial, setTrial] = useState<any>(null);
  const [sheet, setSheet] = useState<any>(null);
  const [income, setIncome] = useState<any>(null);
  const [aging, setAging] = useState<any>(null);

  const rangeParams = useMemo(() => (
    periodNo ? { year, period_no: periodNo } : { year }
  ), [year, periodNo]);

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
      const res: any = await accountingApi.balanceSheet(
        periodNo ? rangeParams : { as_of: asOf.format('YYYY-MM-DD') },
      );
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

  const refresh = () => {
    if (tab === 'trial') fetchTrial();
    else if (tab === 'sheet') fetchSheet();
    else if (tab === 'income') fetchIncome();
    else fetchAging();
  };

  useEffect(() => {
    refresh();
  }, [tab, year, periodNo, asOf, direction]);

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

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><BarChartOutlined /> 财务报表</h2>
        <Space wrap>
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
          ]}
        />
      </Card>
    </div>
  );
};

export default FinancialReports;
