import React, { useEffect, useMemo, useState } from 'react';
import { Button, Card, DatePicker, Input, Select, Space, Switch, Table, Tag, message } from 'antd';
import { ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import { accountingApi } from '../../services/api';

interface SummaryRow {
  account_id: number;
  code: string;
  name: string;
  account_type: string;
  account_type_display: string;
  direction: string;
  direction_display: string;
  opening: string;
  debit: string;
  credit: string;
  closing: string;
}

interface LineRow {
  id: number;
  date: string;
  doc_type: string;
  doc_no: string;
  account_code: string;
  account_name: string;
  description: string;
  debit: string;
  credit: string;
  source_debit: string;
  source_credit: string;
  currency_code: string;
  partner_name: string;
  product_name: string;
  org_name: string;
  kind: string;
}

interface Option {
  label: string;
  value: number;
}

const DOC_TYPE_LABELS: Record<string, string> = {
  journal: '手工凭证',
};

const LedgerQuery: React.FC = () => {
  const [schemaOptions, setSchemaOptions] = useState<Option[]>([]);
  const [accountOptions, setAccountOptions] = useState<Option[]>([]);
  const [schemaId, setSchemaId] = useState<number | undefined>();
  const [accountId, setAccountId] = useState<number | undefined>();
  const [range, setRange] = useState<[Dayjs, Dayjs]>([dayjs().startOf('month'), dayjs()]);
  const [accountCode, setAccountCode] = useState('');
  const [includeZero, setIncludeZero] = useState(false);
  const [summary, setSummary] = useState<SummaryRow[]>([]);
  const [detail, setDetail] = useState<LineRow[]>([]);
  const [detailTitle, setDetailTitle] = useState('');
  const [loading, setLoading] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const [schemaRes, accountRes]: any = await Promise.all([
          accountingApi.schemas({ is_active: 'true' }),
          accountingApi.accounts({ is_active: 'true' }),
        ]);
        const schemas = schemaRes.data?.results || [];
        setSchemaOptions(schemas.map((row: any) => ({ label: row.name, value: row.id })));
        setAccountOptions(
          (accountRes.data?.results || [])
            .filter((row: any) => !row.is_summary)
            .map((row: any) => ({ label: `${row.code} ${row.name}`, value: row.id })),
        );
        const main = schemas.find((row: any) => row.is_default) || schemas[0];
        if (main) setSchemaId(main.id);
      } catch {
        message.error('获取科目/方案失败');
      }
    })();
  }, []);

  const params = useMemo(() => {
    const payload: Record<string, any> = {};
    if (schemaId) payload.schema = schemaId;
    if (range?.[0]) payload.date_from = range[0].format('YYYY-MM-DD');
    if (range?.[1]) payload.date_to = range[1].format('YYYY-MM-DD');
    if (accountId) payload.account = accountId;
    if (accountCode.trim()) payload.account_code = accountCode.trim();
    return payload;
  }, [schemaId, range, accountId, accountCode]);

  const fetchSummary = async () => {
    if (!schemaId) return;
    setLoading(true);
    try {
      const res: any = await accountingApi.ledgerSummary({
        ...params, include_zero: includeZero ? '1' : '0',
      });
      setSummary(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.response?.data?.error || e.message || '获取总账失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, [schemaId, accountId, includeZero]);

  const openDetail = async (row: SummaryRow) => {
    setDetailTitle(`${row.code} ${row.name} 明细账`);
    setDetailLoading(true);
    try {
      const res: any = await accountingApi.ledgerLines({ ...params, account: row.account_id, limit: 1000 });
      setDetail(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.response?.data?.error || e.message || '获取明细账失败');
    } finally {
      setDetailLoading(false);
    }
  };

  const totals = useMemo(() => summary.reduce(
    (acc, row) => ({
      debit: acc.debit + Number(row.debit),
      credit: acc.credit + Number(row.credit),
    }),
    { debit: 0, credit: 0 },
  ), [summary]);

  const summaryColumns = [
    { title: '科目编码', dataIndex: 'code', key: 'code', width: 120 },
    { title: '科目名称', dataIndex: 'name', key: 'name' },
    {
      title: '类别', dataIndex: 'account_type_display', key: 'account_type_display', width: 100,
    },
    { title: '方向', dataIndex: 'direction_display', key: 'direction_display', width: 80 },
    { title: '期初余额', dataIndex: 'opening', key: 'opening', width: 130, align: 'right' as const },
    { title: '本期借方', dataIndex: 'debit', key: 'debit', width: 130, align: 'right' as const },
    { title: '本期贷方', dataIndex: 'credit', key: 'credit', width: 130, align: 'right' as const },
    { title: '期末余额', dataIndex: 'closing', key: 'closing', width: 130, align: 'right' as const },
  ];

  const detailColumns = [
    { title: '日期', dataIndex: 'date', key: 'date', width: 110 },
    {
      title: '来源单据',
      key: 'doc',
      width: 170,
      render: (_: any, row: LineRow) => (
        <Space size={4}>
          <Tag>{DOC_TYPE_LABELS[row.doc_type] || row.doc_type}</Tag>
          <span>{row.doc_no}</span>
        </Space>
      ),
    },
    { title: '摘要', dataIndex: 'description', key: 'description', ellipsis: true },
    { title: '借方', dataIndex: 'debit', key: 'debit', width: 110, align: 'right' as const },
    { title: '贷方', dataIndex: 'credit', key: 'credit', width: 110, align: 'right' as const },
    { title: '币种', dataIndex: 'currency_code', key: 'currency_code', width: 80 },
    { title: '往来单位', dataIndex: 'partner_name', key: 'partner_name', width: 150 },
    { title: '产品', dataIndex: 'product_name', key: 'product_name', width: 140 },
    { title: '组织', dataIndex: 'org_name', key: 'org_name', width: 120 },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}>总账查询</h2>
        <Space wrap>
          <Select
            placeholder="会计方案"
            style={{ width: 160 }}
            value={schemaId}
            onChange={setSchemaId}
            options={schemaOptions}
          />
          <DatePicker.RangePicker
            value={range}
            onChange={(values) => {
              if (values?.[0] && values?.[1]) setRange([values[0], values[1]]);
            }}
            allowClear={false}
          />
          <Select
            allowClear
            showSearch
            optionFilterProp="label"
            placeholder="按科目筛选"
            style={{ width: 240 }}
            value={accountId}
            onChange={setAccountId}
            options={accountOptions}
          />
          <Input
            placeholder="科目编码前缀"
            style={{ width: 140 }}
            value={accountCode}
            onChange={(e) => setAccountCode(e.target.value)}
            onPressEnter={fetchSummary}
          />
          <span>显示零余额</span>
          <Switch checked={includeZero} onChange={setIncludeZero} />
          <Button type="primary" icon={<SearchOutlined />} onClick={fetchSummary}>查询</Button>
          <Button icon={<ReloadOutlined />} onClick={fetchSummary}>刷新</Button>
        </Space>
      </div>

      <Card
        title="科目余额表"
        extra={<span>借方合计 {totals.debit.toFixed(2)} ／ 贷方合计 {totals.credit.toFixed(2)}</span>}
      >
        <Table
          rowKey="account_id"
          columns={summaryColumns}
          dataSource={summary}
          loading={loading}
          pagination={false}
          onRow={(record) => ({
            onClick: () => openDetail(record),
            style: { cursor: 'pointer' },
          })}
        />
      </Card>

      <Card title={detailTitle || '明细账（点击上方科目查看）'} style={{ marginTop: 16 }}>
        <Table
          rowKey="id"
          columns={detailColumns}
          dataSource={detail}
          loading={detailLoading}
          pagination={{ pageSize: 50 }}
          size="small"
          locale={{ emptyText: detailTitle ? '暂无分录' : '点击科目余额表任一行查看明细' }}
        />
      </Card>
    </div>
  );
};

export default LedgerQuery;
