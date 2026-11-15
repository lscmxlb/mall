import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Card, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, CloseCircleOutlined, DeleteOutlined, EditOutlined, PlusOutlined,
  ReloadOutlined, RollbackOutlined, SyncOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { accountingApi, currencyApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface JournalLine {
  id?: number;
  account: number;
  account_code?: string;
  account_name?: string;
  description: string;
  debit: number | string;
  credit: number | string;
}

interface JournalRow {
  id: number;
  doc_no: string;
  doc_date: string;
  description: string;
  schema: number;
  schema_name: string;
  currency: number;
  currency_code: string;
  conversion_rate: string;
  doc_status: string;
  doc_status_display: string;
  posted: string;
  posted_display: string;
  posting_note: string;
  total_debit: string;
  total_credit: string;
  lines: JournalLine[];
}

interface Option {
  label: string;
  value: number;
}

const STATUS_COLORS: Record<string, string> = {
  DR: 'default',
  IP: 'processing',
  CO: 'success',
  CL: 'cyan',
  VO: 'default',
  RE: 'warning',
  NA: 'error',
};

const POSTED_COLORS: Record<string, string> = {
  Y: 'green',
  N: 'default',
  e: 'red',
  p: 'orange',
  b: 'red',
  c: 'red',
  i: 'red',
  y: 'blue',
  E: 'red',
};

const JournalManagement: React.FC = () => {
  const [rows, setRows] = useState<JournalRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [accountOptions, setAccountOptions] = useState<Option[]>([]);
  const [schemaOptions, setSchemaOptions] = useState<Option[]>([]);
  const [currencyOptions, setCurrencyOptions] = useState<Option[]>([]);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [postedFilter, setPostedFilter] = useState<string | undefined>();
  const [keyword, setKeyword] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<JournalRow | null>(null);
  const [saving, setSaving] = useState(false);
  const [form] = Form.useForm();
  const lines = Form.useWatch('lines', form) || [];

  const totals = useMemo(() => {
    const debit = (lines as any[]).reduce((sum, row) => sum + Number(row?.debit || 0), 0);
    const credit = (lines as any[]).reduce((sum, row) => sum + Number(row?.credit || 0), 0);
    return { debit, credit };
  }, [lines]);

  const fetchRows = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (statusFilter) params.doc_status = statusFilter;
      if (postedFilter) params.posted = postedFilter;
      if (keyword.trim()) params.search = keyword.trim();
      const res: any = await accountingApi.journals(params);
      setRows(res.data?.results || []);
    } catch {
      message.error('获取凭证列表失败');
    } finally {
      setLoading(false);
    }
  };

  const fetchOptions = async () => {
    try {
      const [accountRes, schemaRes, currencyRes]: any = await Promise.all([
        accountingApi.accounts({ is_active: 'true' }),
        accountingApi.schemas({ is_active: 'true' }),
        currencyApi.list({ is_active: 'true' }),
      ]);
      setAccountOptions(
        (accountRes.data?.results || [])
          .filter((row: any) => !row.is_summary)
          .map((row: any) => ({ label: `${row.code} ${row.name}`, value: row.id })),
      );
      setSchemaOptions(
        (schemaRes.data?.results || []).map((row: any) => ({ label: row.name, value: row.id })),
      );
      setCurrencyOptions(
        (currencyRes.data?.results || []).map((row: any) => ({
          label: `${row.code} ${row.name}`, value: row.id,
        })),
      );
    } catch {
      message.error('获取基础数据失败');
    }
  };

  useEffect(() => {
    fetchRows();
  }, [statusFilter, postedFilter]);

  useEffect(() => {
    fetchOptions();
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      doc_date: dayjs(),
      conversion_rate: 1,
      lines: [{ debit: 0, credit: 0 }],
    });
    setModalOpen(true);
  };

  const openEdit = (record: JournalRow) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      doc_date: record.doc_date ? dayjs(record.doc_date) : dayjs(),
      schema: record.schema,
      currency: record.currency,
      conversion_rate: Number(record.conversion_rate),
      description: record.description,
      lines: record.lines.map((line) => ({
        account: line.account,
        description: line.description,
        debit: Number(line.debit),
        credit: Number(line.credit),
      })),
    });
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const payload = {
      doc_date: values.doc_date.format('YYYY-MM-DD'),
      schema: values.schema,
      currency: values.currency,
      conversion_rate: values.conversion_rate ?? 1,
      description: values.description || '',
      lines: (values.lines || []).map((line: any) => ({
        account: line.account,
        description: line.description || '',
        debit: line.debit ?? 0,
        credit: line.credit ?? 0,
      })),
    };
    setSaving(true);
    try {
      if (editing) {
        await accountingApi.updateJournal(editing.id, payload);
        message.success('凭证已更新');
      } else {
        await accountingApi.createJournal(payload);
        message.success('凭证已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.message || e.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleAction = async (record: JournalRow, action: string, label: string) => {
    try {
      await accountingApi.journalAction(record.id, action);
      message.success(`${label}成功`);
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.message || e.message || `${label}失败`);
    }
  };

  const handleRepost = async (record: JournalRow) => {
    try {
      await accountingApi.repostJournal(record.id);
      message.success('重过账成功');
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e.message || '重过账失败');
    }
  };

  const handleDelete = async (record: JournalRow) => {
    try {
      await accountingApi.deleteJournal(record.id);
      message.success('凭证已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e.message || '删除失败');
    }
  };

  const columns = [
    { title: '凭证号', dataIndex: 'doc_no', key: 'doc_no', width: 160 },
    { title: '日期', dataIndex: 'doc_date', key: 'doc_date', width: 110 },
    { title: '摘要', dataIndex: 'description', key: 'description', ellipsis: true },
    {
      title: '借方合计', dataIndex: 'total_debit', key: 'total_debit', width: 120, align: 'right' as const,
    },
    {
      title: '贷方合计', dataIndex: 'total_credit', key: 'total_credit', width: 120, align: 'right' as const,
    },
    {
      title: '状态',
      dataIndex: 'doc_status_display',
      key: 'doc_status',
      width: 100,
      render: (_: string, record: JournalRow) => (
        <Tag color={STATUS_COLORS[record.doc_status] || 'default'}>{record.doc_status_display}</Tag>
      ),
    },
    {
      title: '过账',
      dataIndex: 'posted_display',
      key: 'posted',
      width: 110,
      render: (_: string, record: JournalRow) => (
        <Tag color={POSTED_COLORS[record.posted] || 'default'}>
          {record.posted === 'Y' ? '已过账' : record.posted_display}
        </Tag>
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 300,
      render: (_: any, record: JournalRow) => (
        <Space size={4} wrap>
          {record.doc_status === 'DR' && (
            <>
              <Permission required="accounting:journal:update">
                <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
              </Permission>
              <Permission required="accounting:journal:post">
                <Button
                  size="small"
                  type="primary"
                  icon={<CheckCircleOutlined />}
                  onClick={() => handleAction(record, 'complete', '提交过账')}
                >
                  提交过账
                </Button>
              </Permission>
              <Permission required="accounting:journal:delete">
                <Popconfirm title="确认删除该草稿凭证？" onConfirm={() => handleDelete(record)}>
                  <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
                </Popconfirm>
              </Permission>
            </>
          )}
          {record.doc_status === 'CO' && record.posted === 'Y' && (
            <>
              <Permission required="accounting:journal:post">
                <Button size="small" icon={<SyncOutlined />} onClick={() => handleRepost(record)}>重过账</Button>
              </Permission>
              <Permission required="accounting:journal:post">
                <Popconfirm title="确认冲销该凭证？将生成红字分录" onConfirm={() => handleAction(record, 'reverse', '冲销')}>
                  <Button size="small" danger icon={<RollbackOutlined />}>冲销</Button>
                </Popconfirm>
              </Permission>
            </>
          )}
          {record.doc_status === 'CO' && record.posted !== 'Y' && (
            <Popconfirm title="该凭证未成功过账，是否重试过账？" onConfirm={() => handleRepost(record)}>
              <Button size="small" icon={<SyncOutlined />}>重试过账</Button>
            </Popconfirm>
          )}
          {['VO', 'RE'].includes(record.doc_status) && (
            <Tag icon={<CloseCircleOutlined />} color="default">已终结</Tag>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}>凭证管理</h2>
        <Space>
          <Input.Search
            placeholder="凭证号 / 摘要"
            allowClear
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={fetchRows}
            style={{ width: 220 }}
          />
          <Select
            allowClear
            placeholder="单据状态"
            style={{ width: 130 }}
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { label: '草稿', value: 'DR' },
              { label: '已完成', value: 'CO' },
              { label: '已关闭', value: 'CL' },
              { label: '已作废', value: 'VO' },
              { label: '已冲销', value: 'RE' },
            ]}
          />
          <Select
            allowClear
            placeholder="过账状态"
            style={{ width: 130 }}
            value={postedFilter}
            onChange={setPostedFilter}
            options={[
              { label: '已过账', value: 'Y' },
              { label: '未过账', value: 'N' },
              { label: '过账错误', value: 'e' },
            ]}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="accounting:journal:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建凭证</Button>
          </Permission>
        </Space>
      </div>

      <Card>
        <Table
          rowKey="id"
          columns={columns}
          dataSource={rows}
          loading={loading}
          pagination={{ pageSize: 20 }}
        />
      </Card>

      <Modal
        title={editing ? `编辑凭证 ${editing.doc_no}` : '新建凭证'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleSubmit}
        okText="保存"
        confirmLoading={saving}
        width={960}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Space align="start" wrap style={{ width: '100%' }}>
            <Form.Item name="doc_date" label="业务日期" rules={[{ required: true, message: '请选择日期' }]}>
              <DatePicker style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="schema" label="会计方案">
              <Select options={schemaOptions} allowClear placeholder="默认主账套" style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="currency" label="源币种">
              <Select options={currencyOptions} allowClear placeholder="默认本位币" style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="conversion_rate" label="折算汇率" tooltip="源币 → 本位币；本位币凭证为 1">
              <InputNumber min={0.00000001} precision={8} style={{ width: 150 }} />
            </Form.Item>
            <Form.Item name="description" label="摘要">
              <Input style={{ width: 260 }} placeholder="凭证摘要" />
            </Form.Item>
          </Space>

          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 8 }}>
                  <strong>分录</strong>
                  <Button size="small" icon={<PlusOutlined />} onClick={() => add({ debit: 0, credit: 0 })}>
                    添加分录
                  </Button>
                </div>
                {fields.map((field, index) => (
                  <Space key={field.key} align="baseline" wrap style={{ marginBottom: 8 }}>
                    <span style={{ width: 28, display: 'inline-block', color: '#888' }}>{index + 1}</span>
                    <Form.Item
                      name={[field.name, 'account']}
                      rules={[{ required: true, message: '选择科目' }]}
                      style={{ marginBottom: 0 }}
                    >
                      <Select
                        showSearch
                        optionFilterProp="label"
                        options={accountOptions}
                        placeholder="科目"
                        style={{ width: 260 }}
                      />
                    </Form.Item>
                    <Form.Item name={[field.name, 'debit']} style={{ marginBottom: 0 }}>
                      <InputNumber min={0} precision={2} placeholder="借方" style={{ width: 140 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'credit']} style={{ marginBottom: 0 }}>
                      <InputNumber min={0} precision={2} placeholder="贷方" style={{ width: 140 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'description']} style={{ marginBottom: 0 }}>
                      <Input placeholder="行摘要" style={{ width: 200 }} />
                    </Form.Item>
                    <Button
                      size="small"
                      danger
                      icon={<DeleteOutlined />}
                      disabled={fields.length <= 1}
                      onClick={() => remove(field.name)}
                    />
                  </Space>
                ))}
                <div style={{ textAlign: 'right', marginTop: 4 }}>
                  <Space size="large">
                    <span>借方合计：<strong>{totals.debit.toFixed(2)}</strong></span>
                    <span>贷方合计：<strong>{totals.credit.toFixed(2)}</strong></span>
                    <Tag color={totals.debit === totals.credit ? 'green' : 'red'}>
                      {totals.debit === totals.credit ? '借贷平衡' : '借贷不平衡'}
                    </Tag>
                  </Space>
                </div>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>
    </div>
  );
};

export default JournalManagement;
