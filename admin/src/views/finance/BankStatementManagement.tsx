import React, { useEffect, useState } from 'react';
import {
  Table, Button, Drawer, Descriptions, Modal, Form, Input, InputNumber, Select, Space, Tag,
  DatePicker, message,
} from 'antd';
import {
  CheckCircleOutlined, DisconnectOutlined, EyeOutlined, PlusOutlined, ReloadOutlined,
  StopOutlined, ThunderboltOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { bankAccountApi, bankStatementApi, paymentApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  imported: { label: '已导入', color: 'default' },
  partial: { label: '部分匹配', color: 'warning' },
  reconciled: { label: '已对账', color: 'success' },
};

const MATCH_META: Record<string, { label: string; color: string }> = {
  unmatched: { label: '未匹配', color: 'error' },
  matched: { label: '已匹配', color: 'success' },
  ignored: { label: '已忽略', color: 'default' },
};

const BankStatementManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ bank_account?: number; status?: string }>({});
  const [accounts, setAccounts] = useState<any[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [importVisible, setImportVisible] = useState(false);
  const [importForm] = Form.useForm();

  const [matchLine, setMatchLine] = useState<any>(null);
  const [matchVisible, setMatchVisible] = useState(false);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [matchPayment, setMatchPayment] = useState<number | undefined>();

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.bank_account) params.bank_account = f.bank_account;
      if (f.status) params.status = f.status;
      const res = await bankStatementApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData(1);
    bankAccountApi.list()
      .then((res) => setAccounts(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await bankStatementApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const refreshDetail = async (id: number) => {
    const res = await bankStatementApi.detail(id);
    setDetail(res.data);
  };

  const handleImport = async () => {
    const values = await importForm.validateFields();
    try {
      const res = await bankStatementApi.create({
        bank_account: values.bank_account,
        statement_no: values.statement_no || '',
        statement_date: values.statement_date.format('YYYY-MM-DD'),
        begin_balance: values.begin_balance ?? 0,
        end_balance: values.end_balance ?? 0,
        note: values.note || '',
        csv_text: values.csv_text,
      });
      message.success('对账单已导入');
      setImportVisible(false);
      fetchData(page);
      setDetail(res.data);
      setDetailVisible(true);
    } catch (e: any) {
      message.error(e?.message || '导入失败');
    }
  };

  const handleAutoMatch = async () => {
    if (!detail) return;
    try {
      const res = await bankStatementApi.autoMatch(detail.id);
      message.success(`自动匹配 ${res.data?.matched ?? 0} 条，未匹配 ${res.data?.unmatched ?? 0} 条`);
      setDetail(res.data?.statement || null);
      refreshDetail(detail.id);
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '自动匹配失败');
    }
  };

  const openMatch = async (line: any) => {
    setMatchLine(line);
    setMatchPayment(undefined);
    setMatchVisible(true);
    try {
      const res = await paymentApi.list({
        direction: line.direction, doc_status: 'CO', page_size: 100,
      });
      setCandidates(res.data?.results || []);
    } catch {
      setCandidates([]);
    }
  };

  const handleMatch = async () => {
    if (!detail || !matchLine || !matchPayment) {
      message.warning('请选择收付款单');
      return;
    }
    try {
      const res = await bankStatementApi.matchLine(detail.id, matchLine.id, matchPayment);
      setDetail(res.data);
      setMatchVisible(false);
      fetchData(page);
      message.success('已匹配');
    } catch (e: any) {
      message.error(e?.message || '匹配失败');
    }
  };

  const handleLineAction = async (line: any, action: 'unmatch' | 'ignore') => {
    if (!detail) return;
    try {
      const res = action === 'unmatch'
        ? await bankStatementApi.unmatchLine(detail.id, line.id)
        : await bankStatementApi.ignoreLine(detail.id, line.id);
      setDetail(res.data);
      fetchData(page);
      message.success(action === 'unmatch' ? '已取消匹配' : '已忽略');
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const columns = [
    { title: '对账单号', dataIndex: 'statement_no', key: 'statement_no', width: 170 },
    { title: '银行账户', dataIndex: 'bank_account_name', key: 'bank_account_name' },
    { title: '对账日期', dataIndex: 'statement_date', key: 'statement_date', width: 120 },
    {
      title: '收入 / 支出', key: 'totals',
      render: (_: any, r: any) => `¥${r.deposits_total} / ¥${r.withdrawals_total}`,
    },
    {
      title: '期末余额', dataIndex: 'end_balance', key: 'end_balance', align: 'right' as const,
      render: (v: string) => `¥${v}`,
    },
    {
      title: '匹配情况', key: 'lines',
      render: (_: any, r: any) => `${r.line_count - r.unmatched_count}/${r.line_count}`,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (v: string, r: any) => (
        <Tag color={(STATUS_META[v] || {}).color || 'default'}>{r.status_display}</Tag>
      ),
    },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, record: any) => (
        <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>
          明细
        </Button>
      ),
    },
  ];

  const recon = detail?.reconciliation;

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>银行对账</h2>
        <Space>
          <Permission required="finance:bank:manage">
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => {
                importForm.resetFields();
                importForm.setFieldsValue({
                  statement_date: dayjs(), begin_balance: 0, end_balance: 0,
                  csv_text: '日期,摘要,流水号,收入,支出\n',
                });
                setImportVisible(true);
              }}
            >
              导入对账单
            </Button>
          </Permission>
          <Button icon={<ReloadOutlined />} onClick={() => fetchData(page)}>刷新</Button>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 220 }}
          placeholder="银行账户"
          allowClear
          value={filters.bank_account}
          onChange={(v) => setFilters({ ...filters, bank_account: v })}
        >
          {accounts.map((a) => <Option key={a.id} value={a.id}>{a.name}（{a.code}）</Option>)}
        </Select>
        <Select
          style={{ width: 140 }}
          placeholder="状态"
          allowClear
          value={filters.status}
          onChange={(v) => setFilters({ ...filters, status: v })}
        >
          {Object.entries(STATUS_META).map(([k, m]) => <Option key={k} value={k}>{m.label}</Option>)}
        </Select>
        <Button type="primary" onClick={() => fetchData(1)}>查询</Button>
        <Button onClick={() => { setFilters({}); fetchData(1, {}); }}>重置</Button>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        columns={columns}
        dataSource={data}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Drawer
        title={detail ? `对账单 ${detail.statement_no}` : '对账单'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={900}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="银行账户">
                {detail.bank_account_name}（{detail.bank_account_no || '-'}）
              </Descriptions.Item>
              <Descriptions.Item label="对账日期">{detail.statement_date}</Descriptions.Item>
              <Descriptions.Item label="收入合计">¥{detail.deposits_total}</Descriptions.Item>
              <Descriptions.Item label="支出合计">¥{detail.withdrawals_total}</Descriptions.Item>
              <Descriptions.Item label="期初 / 期末余额">
                ¥{detail.begin_balance} / ¥{detail.end_balance}
              </Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={(STATUS_META[detail.status] || {}).color || 'default'}>
                  {detail.status_display}
                </Tag>
              </Descriptions.Item>
            </Descriptions>

            {recon && (
              <Descriptions
                title="调节表"
                column={2}
                bordered
                size="small"
                style={{ marginBottom: 16 }}
              >
                <Descriptions.Item label="账面余额">¥{recon.book_balance}</Descriptions.Item>
                <Descriptions.Item label="未达收款">¥{recon.unmatched_deposits}</Descriptions.Item>
                <Descriptions.Item label="未达付款">¥{recon.unmatched_withdrawals}</Descriptions.Item>
                <Descriptions.Item label="调整后账面">¥{recon.adjusted_book_balance}</Descriptions.Item>
                <Descriptions.Item label="对账单期末">¥{recon.statement_end_balance}</Descriptions.Item>
                <Descriptions.Item label="差异">
                  <Tag color={Number(recon.difference) === 0 ? 'success' : 'error'}>
                    ¥{recon.difference}
                  </Tag>
                </Descriptions.Item>
              </Descriptions>
            )}

            <div style={{ marginBottom: 12 }}>
              <Permission required="finance:bank:match">
                <Button type="primary" icon={<ThunderboltOutlined />} onClick={handleAutoMatch}>
                  自动匹配
                </Button>
              </Permission>
            </div>

            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.lines || []}
              columns={[
                { title: '日期', dataIndex: 'value_date', key: 'value_date', width: 110 },
                { title: '摘要', dataIndex: 'description', key: 'description' },
                { title: '流水号', dataIndex: 'reference', key: 'reference', width: 120 },
                {
                  title: '收入', dataIndex: 'deposit_amount', key: 'deposit_amount',
                  align: 'right' as const,
                  render: (v: string) => (Number(v) ? `¥${v}` : '-'),
                },
                {
                  title: '支出', dataIndex: 'withdrawal_amount', key: 'withdrawal_amount',
                  align: 'right' as const,
                  render: (v: string) => (Number(v) ? `¥${v}` : '-'),
                },
                {
                  title: '匹配', dataIndex: 'match_status', key: 'match_status', width: 100,
                  render: (v: string, r: any) => (
                    <Tag color={(MATCH_META[v] || {}).color || 'default'}>
                      {r.status_display || (MATCH_META[v] || {}).label || v}
                    </Tag>
                  ),
                },
                {
                  title: '收付款', key: 'payment',
                  render: (_: any, r: any) => r.payment_doc_no || '-',
                },
                {
                  title: '操作', key: 'action', width: 170,
                  render: (_: any, r: any) => (
                    <Space size={0}>
                      {r.match_status === 'unmatched' && (
                        <>
                          <Permission required="finance:bank:match">
                            <Button
                              type="link"
                              size="small"
                              icon={<CheckCircleOutlined />}
                              onClick={() => openMatch(r)}
                            >
                              匹配
                            </Button>
                          </Permission>
                          <Permission required="finance:bank:match">
                            <Button
                              type="link"
                              size="small"
                              icon={<StopOutlined />}
                              onClick={() => handleLineAction(r, 'ignore')}
                            >
                              忽略
                            </Button>
                          </Permission>
                        </>
                      )}
                      {r.match_status === 'matched' && (
                        <Permission required="finance:bank:match">
                          <Button
                            type="link"
                            size="small"
                            icon={<DisconnectOutlined />}
                            onClick={() => handleLineAction(r, 'unmatch')}
                          >
                            取消匹配
                          </Button>
                        </Permission>
                      )}
                    </Space>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="导入对账单"
        open={importVisible}
        onOk={handleImport}
        onCancel={() => setImportVisible(false)}
        okText="导入"
        width={640}
      >
        <Form form={importForm} layout="vertical">
          <Form.Item name="bank_account" label="银行账户" rules={[{ required: true, message: '请选择账户' }]}>
            <Select>
              {accounts.map((a) => <Option key={a.id} value={a.id}>{a.name}（{a.code}）</Option>)}
            </Select>
          </Form.Item>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item
              name="statement_no"
              label="对账单号（留空自动取号）"
              style={{ width: 260 }}
            >
              <Input />
            </Form.Item>
            <Form.Item name="statement_date" label="对账日期" rules={[{ required: true }]}>
              <DatePicker />
            </Form.Item>
          </Space>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="begin_balance" label="期初余额">
              <InputNumber precision={2} style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="end_balance" label="期末余额">
              <InputNumber precision={2} style={{ width: 180 }} />
            </Form.Item>
          </Space>
          <Form.Item
            name="csv_text"
            label="CSV 内容（列：日期,摘要,流水号,收入,支出）"
            rules={[{ required: true, message: '请粘贴对账单内容' }]}
          >
            <Input.TextArea rows={8} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="匹配收付款"
        open={matchVisible}
        onOk={handleMatch}
        onCancel={() => setMatchVisible(false)}
        okText="确认匹配"
      >
        {matchLine && (
          <div style={{ color: '#666', marginBottom: 12 }}>
            {matchLine.value_date} {matchLine.description || ''}：
            {matchLine.direction === 'receive' ? '收入' : '支出'} ¥{matchLine.amount}
          </div>
        )}
        <Select
          style={{ width: '100%' }}
          placeholder="选择日期相近、金额一致的收付款单"
          value={matchPayment}
          onChange={setMatchPayment}
          showSearch
          optionFilterProp="children"
        >
          {candidates.map((p) => (
            <Option key={p.id} value={p.id}>
              {p.doc_no} {p.doc_date} ¥{p.amount} {p.partner_name || ''}
            </Option>
          ))}
        </Select>
      </Modal>
    </div>
  );
};

export default BankStatementManagement;
