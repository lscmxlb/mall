import React, { useEffect, useState } from 'react';
import {
  Table, Button, Drawer, Descriptions, Modal, Form, Input, InputNumber, Select, Space, Tag,
  DatePicker, Popconfirm, message,
} from 'antd';
import {
  EyeOutlined, MinusCircleOutlined, PlusOutlined, ReloadOutlined, RollbackOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { accountingApi, cashApi, currencyApi, partnerApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  DR: { label: '草稿', color: 'default' },
  CO: { label: '已完成', color: 'success' },
  RE: { label: '已冲销', color: 'error' },
};

const POSTED_META: Record<string, string> = {
  Y: '已过账',
  N: '未过账',
  e: '过账失败',
};

const CashManagement: React.FC = () => {
  const [books, setBooks] = useState<any[]>([]);
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [filters, setFilters] = useState<{ cash_book?: number; doc_status?: string }>({});

  const [glAccounts, setGlAccounts] = useState<any[]>([]);
  const [currencyList, setCurrencyList] = useState<any[]>([]);
  const [partners, setPartners] = useState<any[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [createVisible, setCreateVisible] = useState(false);
  const [createForm] = Form.useForm();

  const [bookVisible, setBookVisible] = useState(false);
  const [bookForm] = Form.useForm();

  const fetchBooks = async () => {
    try {
      const res = await cashApi.books();
      setBooks(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载现金账户失败');
    }
  };

  const fetchData = async (p = 1, f = filters) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (f.cash_book) params.cash_book = f.cash_book;
      if (f.doc_status) params.doc_status = f.doc_status;
      const res = await cashApi.list(params);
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
    fetchBooks();
    fetchData(1);
    accountingApi.accounts({ is_active: 'true' })
      .then((res: any) => setGlAccounts(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
    currencyApi.list({ is_active: 'true' })
      .then((res: any) => setCurrencyList(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
    partnerApi.list({ is_active: 'true', page_size: 200 })
      .then((res) => setPartners(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await cashApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const handleCreate = async () => {
    const values = await createForm.validateFields();
    try {
      await cashApi.create({
        cash_book: values.cash_book,
        doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
        description: values.description || '',
        lines: (values.lines || []).map((line: any) => ({
          kind: line.kind,
          account: line.account,
          amount: line.amount,
          description: line.description || '',
          partner: line.partner || undefined,
        })),
      });
      message.success('现金单据已登记并过账');
      setCreateVisible(false);
      fetchData(page);
      fetchBooks();
    } catch (e: any) {
      message.error(e?.message || '登记失败');
    }
  };

  const handleBookCreate = async () => {
    const values = await bookForm.validateFields();
    try {
      await cashApi.createBook(values);
      message.success('现金账户已保存');
      setBookVisible(false);
      fetchBooks();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const handleReverse = async (record: any) => {
    try {
      await cashApi.action(record.id, 'reverse');
      message.success('已冲销');
      fetchData(page);
      fetchBooks();
    } catch (e: any) {
      message.error(e?.message || '冲销失败');
    }
  };

  const bookColumns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 120 },
    { title: '现金账户', dataIndex: 'name', key: 'name' },
    {
      title: '记账科目', key: 'gl',
      render: (_: any, r: any) => `${r.gl_account_code || '-'} ${r.gl_account_name || ''}`,
    },
    { title: '币种', dataIndex: 'currency_code', key: 'currency_code', width: 80 },
    {
      title: '余额', dataIndex: 'balance', key: 'balance', align: 'right' as const,
      render: (v: string) => `¥${v}`,
    },
  ];

  const columns = [
    { title: '单号', dataIndex: 'doc_no', key: 'doc_no', width: 170 },
    { title: '现金账户', dataIndex: 'cash_book_name', key: 'cash_book_name' },
    { title: '日期', dataIndex: 'doc_date', key: 'doc_date', width: 110 },
    { title: '收入', dataIndex: 'inflow', key: 'inflow', align: 'right' as const, render: (v: string) => `¥${v}` },
    { title: '支出', dataIndex: 'outflow', key: 'outflow', align: 'right' as const, render: (v: string) => `¥${v}` },
    {
      title: '状态', dataIndex: 'doc_status', key: 'doc_status',
      render: (v: string, r: any) => (
        <>
          <Tag color={(STATUS_META[v] || {}).color || 'default'}>{r.status_display || v}</Tag>
          <Tag color={r.posted === 'Y' ? 'success' : 'warning'}>{POSTED_META[r.posted] || r.posted}</Tag>
        </>
      ),
    },
    { title: '摘要', dataIndex: 'description', key: 'description', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 200,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>
            详情
          </Button>
          {record.doc_status === 'CO' && (
            <Permission required="finance:cash:reverse">
              <Popconfirm title="确认冲销该现金单据？" onConfirm={() => handleReverse(record)}>
                <Button type="link" size="small" danger icon={<RollbackOutlined />}>冲销</Button>
              </Popconfirm>
            </Permission>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>现金日记账</h2>
        <Space>
          <Permission required="finance:cash:create">
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => {
                createForm.resetFields();
                createForm.setFieldsValue({
                  doc_date: dayjs(),
                  lines: [{ kind: 'out', amount: undefined }],
                });
                setCreateVisible(true);
              }}
            >
              登记现金收支
            </Button>
          </Permission>
          <Permission required="finance:bank:manage">
            <Button
              icon={<PlusOutlined />}
              onClick={() => {
                bookForm.resetFields();
                bookForm.setFieldsValue({ is_active: true });
                setBookVisible(true);
              }}
            >
              现金账户
            </Button>
          </Permission>
          <Button icon={<ReloadOutlined />} onClick={() => { fetchBooks(); fetchData(page); }}>刷新</Button>
        </Space>
      </div>

      <div style={{ marginBottom: 8, fontWeight: 500 }}>现金账户余额</div>
      <Table
        size="small"
        rowKey="id"
        pagination={false}
        style={{ marginBottom: 24 }}
        dataSource={books}
        columns={bookColumns}
      />

      <div style={{ marginBottom: 12 }}>
        <Space wrap>
          <Select
            style={{ width: 200 }}
            placeholder="现金账户"
            allowClear
            value={filters.cash_book}
            onChange={(v) => setFilters({ ...filters, cash_book: v })}
          >
            {books.map((b) => <Option key={b.id} value={b.id}>{b.name}（{b.code}）</Option>)}
          </Select>
          <Select
            style={{ width: 140 }}
            placeholder="单据状态"
            allowClear
            value={filters.doc_status}
            onChange={(v) => setFilters({ ...filters, doc_status: v })}
          >
            {Object.entries(STATUS_META).map(([k, m]) => <Option key={k} value={k}>{m.label}</Option>)}
          </Select>
          <Button type="primary" onClick={() => fetchData(1)}>查询</Button>
          <Button onClick={() => { setFilters({}); fetchData(1, {}); }}>重置</Button>
        </Space>
      </div>

      <Table
        rowKey="id"
        loading={loading}
        columns={columns}
        dataSource={data}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Drawer
        title={detail ? `现金单据 ${detail.doc_no}` : '现金单据'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={720}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="单号">{detail.doc_no}</Descriptions.Item>
              <Descriptions.Item label="现金账户">{detail.cash_book_name}</Descriptions.Item>
              <Descriptions.Item label="日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="状态">
                {detail.status_display}（{POSTED_META[detail.posted] || detail.posted}）
              </Descriptions.Item>
              <Descriptions.Item label="收入">¥{detail.inflow}</Descriptions.Item>
              <Descriptions.Item label="支出">¥{detail.outflow}</Descriptions.Item>
              <Descriptions.Item label="摘要" span={2}>{detail.description || '-'}</Descriptions.Item>
              {detail.posting_note && (
                <Descriptions.Item label="过账备注" span={2}>{detail.posting_note}</Descriptions.Item>
              )}
            </Descriptions>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.lines || []}
              columns={[
                {
                  title: '方向', dataIndex: 'kind', key: 'kind',
                  render: (v: string, r: any) => (
                    <Tag color={v === 'in' ? 'green' : 'red'}>{r.kind_display}</Tag>
                  ),
                },
                {
                  title: '对方科目', key: 'account',
                  render: (_: any, r: any) => `${r.account_code} ${r.account_name}`,
                },
                { title: '金额', dataIndex: 'amount', key: 'amount', align: 'right' as const, render: (v: string) => `¥${v}` },
                { title: '往来单位', dataIndex: 'partner_name', key: 'partner_name', render: (v: string) => v || '-' },
                { title: '说明', dataIndex: 'description', key: 'description', render: (v: string) => v || '-' },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="登记现金收支"
        open={createVisible}
        onOk={handleCreate}
        onCancel={() => setCreateVisible(false)}
        okText="登记并过账"
        width={760}
      >
        <Form form={createForm} layout="vertical">
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item
              name="cash_book"
              label="现金账户"
              rules={[{ required: true, message: '请选择现金账户' }]}
              style={{ width: 260 }}
            >
              <Select>
                {books.map((b) => <Option key={b.id} value={b.id}>{b.name}（{b.code}）</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="doc_date" label="业务日期" rules={[{ required: true }]}>
              <DatePicker />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="摘要">
            <Input />
          </Form.Item>

          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <>
                {fields.map((field) => (
                  <Space key={field.key} style={{ display: 'flex' }} align="start" wrap>
                    <Form.Item
                      name={[field.name, 'kind']}
                      rules={[{ required: true, message: '方向' }]}
                    >
                      <Select style={{ width: 90 }}>
                        <Option value="in">收入</Option>
                        <Option value="out">支出</Option>
                      </Select>
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'account']}
                      rules={[{ required: true, message: '对方科目' }]}
                    >
                      <Select showSearch optionFilterProp="children" style={{ width: 240 }} placeholder="对方科目">
                        {glAccounts.filter((a) => !a.is_summary).map((a) => (
                          <Option key={a.id} value={a.id}>{a.code} {a.name}</Option>
                        ))}
                      </Select>
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'amount']}
                      rules={[{ required: true, message: '金额' }]}
                    >
                      <InputNumber min={0.01} precision={2} placeholder="金额" style={{ width: 120 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'partner']}>
                      <Select
                        allowClear
                        showSearch
                        optionFilterProp="children"
                        placeholder="往来单位（选填）"
                        style={{ width: 180 }}
                      >
                        {partners.map((p) => <Option key={p.id} value={p.id}>{p.name}</Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item name={[field.name, 'description']}>
                      <Input placeholder="说明" style={{ width: 160 }} />
                    </Form.Item>
                    <MinusCircleOutlined
                      style={{ marginTop: 8, color: '#999' }}
                      onClick={() => remove(field.name)}
                    />
                  </Space>
                ))}
                <Button type="dashed" block icon={<PlusOutlined />} onClick={() => add({ kind: 'out' })}>
                  添加明细
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Modal
        title="新建现金账户"
        open={bookVisible}
        onOk={handleBookCreate}
        onCancel={() => setBookVisible(false)}
        okText="保存"
      >
        <Form form={bookForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true, message: '请输入编码' }]}>
            <Input placeholder="如 CASH-001" />
          </Form.Item>
          <Form.Item name="name" label="账户名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item
            name="gl_account"
            label="记账科目（库存现金明细）"
            rules={[{ required: true, message: '请选择科目' }]}
          >
            <Select showSearch optionFilterProp="children">
              {glAccounts.filter((a) => !a.is_summary).map((a) => (
                <Option key={a.id} value={a.id}>{a.code} {a.name}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="currency" label="币种" rules={[{ required: true, message: '请选择币种' }]}>
            <Select showSearch optionFilterProp="children">
              {currencyList.map((c) => <Option key={c.id} value={c.id}>{c.code} {c.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CashManagement;
