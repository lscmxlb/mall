import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, Select, Space, Tag, Tabs, Descriptions,
  Drawer, DatePicker, Popconfirm, message,
} from 'antd';
import {
  CheckCircleOutlined, EyeOutlined, FileTextOutlined, PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { accountingApi, taxApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const TAXPAYER_OPTIONS = [
  { value: 'general', label: '一般纳税人' },
  { value: 'small', label: '小规模纳税人' },
];

const TAX_TYPE_OPTIONS = [
  { value: 'sales', label: '销项税' },
  { value: 'purchase', label: '进项税' },
  { value: 'both', label: '销项/进项' },
];

const DECLARATION_STATUS: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  filed: { label: '已申报', color: 'success' },
};

const TaxManagement: React.FC = () => {
  const [tab, setTab] = useState('taxes');
  const currentYear = dayjs().year();

  const [taxes, setTaxes] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [taxLoading, setTaxLoading] = useState(false);
  const [taxFilter, setTaxFilter] = useState<{ taxpayer_type?: string; tax_type?: string }>({});
  const [taxVisible, setTaxVisible] = useState(false);
  const [taxTarget, setTaxTarget] = useState<any>(null);
  const [taxForm] = Form.useForm();

  const [year, setYear] = useState(currentYear);
  const [periods, setPeriods] = useState<any[]>([]);
  const [selectedPeriod, setSelectedPeriod] = useState<number | undefined>();
  const [declarations, setDeclarations] = useState<any[]>([]);
  const [declLoading, setDeclLoading] = useState(false);
  const [summary, setSummary] = useState<any>(null);
  const [generateVisible, setGenerateVisible] = useState(false);
  const [generateForm] = Form.useForm();
  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const fetchTaxes = async (f = taxFilter) => {
    setTaxLoading(true);
    try {
      const res = await taxApi.list(f);
      setTaxes(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载税种失败');
    } finally {
      setTaxLoading(false);
    }
  };

  const fetchPeriods = async (y = year) => {
    try {
      const res: any = await accountingApi.periods({ year: y });
      const rows = res.data?.results || [];
      setPeriods(rows);
      if (rows.length && !rows.some((p: any) => p.id === selectedPeriod)) {
        const open = rows.find((p: any) => p.id === selectedPeriod) || rows[0];
        setSelectedPeriod(open.id);
      }
    } catch (e: any) {
      message.error(e?.message || '加载期间失败');
    }
  };

  const fetchDeclarations = async () => {
    setDeclLoading(true);
    try {
      const res = await taxApi.declarations({ year });
      setDeclarations(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载申报单失败');
    } finally {
      setDeclLoading(false);
    }
  };

  const fetchSummary = async (periodId?: number) => {
    if (!periodId) {
      setSummary(null);
      return;
    }
    try {
      const res = await taxApi.summary(periodId);
      setSummary(res.data);
    } catch {
      setSummary(null);
    }
  };

  useEffect(() => {
    fetchTaxes();
    taxApi.categories()
      .then((res) => setCategories(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  useEffect(() => {
    fetchPeriods(year);
    fetchDeclarations();
  }, [year]);

  useEffect(() => {
    fetchSummary(selectedPeriod);
  }, [selectedPeriod, declarations]);

  const openTax = (record?: any) => {
    setTaxTarget(record || null);
    taxForm.resetFields();
    if (record) {
      taxForm.setFieldsValue({
        ...record,
        rate: Number(record.rate),
        valid_from: record.valid_from ? dayjs(record.valid_from) : undefined,
        valid_to: record.valid_to ? dayjs(record.valid_to) : undefined,
      });
    } else {
      taxForm.setFieldsValue({ tax_type: 'both', taxpayer_type: 'general', is_active: true, sort: 0 });
    }
    setTaxVisible(true);
  };

  const submitTax = async () => {
    const values = await taxForm.validateFields();
    const payload = {
      ...values,
      valid_from: values.valid_from ? values.valid_from.format('YYYY-MM-DD') : null,
      valid_to: values.valid_to ? values.valid_to.format('YYYY-MM-DD') : null,
    };
    try {
      if (taxTarget) {
        await taxApi.update(taxTarget.id, payload);
      } else {
        await taxApi.create(payload);
      }
      message.success('税种已保存');
      setTaxVisible(false);
      fetchTaxes();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openGenerate = () => {
    generateForm.resetFields();
    generateForm.setFieldsValue({ period: selectedPeriod, declaration_type: 'output' });
    setGenerateVisible(true);
  };

  const submitGenerate = async () => {
    const values = await generateForm.validateFields();
    try {
      const res = await taxApi.generate({
        period: values.period,
        declaration_type: values.declaration_type,
        note: values.note || '',
      });
      message.success(`申报单已生成，税额 ¥${res.data?.declaration?.tax_amount ?? '0.00'}`);
      setGenerateVisible(false);
      setSelectedPeriod(values.period);
      fetchDeclarations();
    } catch (e: any) {
      message.error(e?.message || '生成失败');
    }
  };

  const handleFile = async (record: any) => {
    try {
      await taxApi.file(record.id);
      message.success('已标记申报');
      fetchDeclarations();
    } catch (e: any) {
      message.error(e?.message || '申报失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await taxApi.declaration(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const taxColumns = [
    { title: '税率码', dataIndex: 'code', key: 'code', width: 110 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '税率', dataIndex: 'rate_display', key: 'rate_display', width: 90 },
    {
      title: '纳税人', dataIndex: 'taxpayer_type', key: 'taxpayer_type', width: 120,
      render: (v: string) => (TAXPAYER_OPTIONS.find((o) => o.value === v) || {}).label || v,
    },
    {
      title: '方向', dataIndex: 'tax_type', key: 'tax_type', width: 100,
      render: (v: string) => (TAX_TYPE_OPTIONS.find((o) => o.value === v) || {}).label || v,
    },
    { title: '税组', dataIndex: 'category_name', key: 'category_name', render: (v: string) => v || '-' },
    {
      title: '有效期', key: 'valid',
      render: (_: any, r: any) => `${r.valid_from || '-'} ~ ${r.valid_to || '-'}`,
    },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'success' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, record: any) => (
        <Permission required="finance:tax:manage">
          <Button type="link" size="small" onClick={() => openTax(record)}>编辑</Button>
        </Permission>
      ),
    },
  ];

  const declarationColumns = [
    { title: '期间', dataIndex: 'period_label', key: 'period_label', width: 110 },
    {
      title: '类型', dataIndex: 'declaration_type', key: 'declaration_type', width: 110,
      render: (v: string, r: any) => (
        <Tag color={v === 'output' ? 'blue' : 'purple'}>{r.type_display}</Tag>
      ),
    },
    {
      title: '计税金额', dataIndex: 'taxable_amount', key: 'taxable_amount', align: 'right' as const,
      render: (v: string) => `¥${v}`,
    },
    {
      title: '税额', dataIndex: 'tax_amount', key: 'tax_amount', align: 'right' as const,
      render: (v: string) => `¥${v}`,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (v: string, r: any) => (
        <Tag color={(DECLARATION_STATUS[v] || {}).color || 'default'}>
          {r.status_display || (DECLARATION_STATUS[v] || {}).label || v}
        </Tag>
      ),
    },
    { title: '申报时间', dataIndex: 'filed_at', key: 'filed_at', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 180,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>
            详情
          </Button>
          {record.status === 'draft' && (
            <Permission required="finance:tax:declare">
              <Popconfirm title="确认标记为已申报？" onConfirm={() => handleFile(record)}>
                <Button type="link" size="small" icon={<CheckCircleOutlined />}>申报</Button>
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
        <h2>税务管理</h2>
        <Space>
          {tab === 'taxes' ? (
            <Permission required="finance:tax:manage">
              <Button type="primary" icon={<PlusOutlined />} onClick={() => openTax()}>新建税种</Button>
            </Permission>
          ) : (
            <Permission required="finance:tax:declare">
              <Button type="primary" icon={<FileTextOutlined />} onClick={openGenerate}>
                生成申报单
              </Button>
            </Permission>
          )}
          <Button
            icon={<ReloadOutlined />}
            onClick={() => (tab === 'taxes' ? fetchTaxes() : fetchDeclarations())}
          >
            刷新
          </Button>
        </Space>
      </div>

      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'taxes',
            label: '税种维护',
            children: (
              <>
                <Space style={{ marginBottom: 16 }}>
                  <Select
                    style={{ width: 150 }}
                    placeholder="纳税人身份"
                    allowClear
                    value={taxFilter.taxpayer_type}
                    onChange={(v) => { const f = { ...taxFilter, taxpayer_type: v }; setTaxFilter(f); fetchTaxes(f); }}
                  >
                    {TAXPAYER_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
                  </Select>
                  <Select
                    style={{ width: 140 }}
                    placeholder="税种方向"
                    allowClear
                    value={taxFilter.tax_type}
                    onChange={(v) => { const f = { ...taxFilter, tax_type: v }; setTaxFilter(f); fetchTaxes(f); }}
                  >
                    {TAX_TYPE_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
                  </Select>
                </Space>
                <Table
                  rowKey="id"
                  loading={taxLoading}
                  columns={taxColumns}
                  dataSource={taxes}
                  pagination={false}
                />
              </>
            ),
          },
          {
            key: 'declarations',
            label: '税务申报',
            children: (
              <>
                <Space style={{ marginBottom: 16 }} wrap>
                  <Select style={{ width: 110 }} value={year} onChange={setYear}>
                    {[currentYear - 2, currentYear - 1, currentYear, currentYear + 1].map((y) => (
                      <Option key={y} value={y}>{y} 年</Option>
                    ))}
                  </Select>
                  <Select
                    style={{ width: 150 }}
                    placeholder="会计期间"
                    value={selectedPeriod}
                    onChange={setSelectedPeriod}
                  >
                    {periods.map((p) => (
                      <Option key={p.id} value={p.id}>{p.year}-{String(p.period_no).padStart(2, '0')}</Option>
                    ))}
                  </Select>
                </Space>

                {summary && (
                  <Descriptions
                    bordered
                    size="small"
                    column={3}
                    style={{ marginBottom: 16 }}
                    title={`期间税额汇总（${periods.find((p) => p.id === selectedPeriod)?.year || ''}-${String(periods.find((p) => p.id === selectedPeriod)?.period_no || '').padStart(2, '0')}）`}
                  >
                    <Descriptions.Item label="销项税额">¥{summary.output_tax}</Descriptions.Item>
                    <Descriptions.Item label="进项税额">¥{summary.input_tax}</Descriptions.Item>
                    <Descriptions.Item label="应纳增值税">
                      <Tag color={Number(summary.payable_tax) > 0 ? 'error' : 'success'}>
                        ¥{summary.payable_tax}
                      </Tag>
                    </Descriptions.Item>
                  </Descriptions>
                )}

                <Table
                  rowKey="id"
                  loading={declLoading}
                  columns={declarationColumns}
                  dataSource={declarations}
                  pagination={false}
                />
              </>
            ),
          },
        ]}
      />

      <Modal
        title={taxTarget ? '编辑税种' : '新建税种'}
        open={taxVisible}
        onOk={submitTax}
        onCancel={() => setTaxVisible(false)}
        okText="保存"
        width={560}
      >
        <Form form={taxForm} layout="vertical">
          <Form.Item name="code" label="税率码" rules={[{ required: true, message: '请输入税率码' }]}>
            <Input placeholder="如 vat_13" disabled={!!taxTarget} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="如 增值税 13%" />
          </Form.Item>
          <Form.Item
            name="rate"
            label="税率（小数，如 0.13）"
            rules={[{ required: true, message: '请输入税率' }]}
          >
            <InputNumber min={0} max={1} step={0.01} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="taxpayer_type" label="适用纳税人身份" rules={[{ required: true }]}>
            <Select>
              {TAXPAYER_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="category" label="税组">
            <Select allowClear>
              {categories.map((c) => <Option key={c.id} value={c.id}>{c.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="tax_type" label="税种方向">
            <Select>
              {TAX_TYPE_OPTIONS.map((o) => <Option key={o.value} value={o.value}>{o.label}</Option>)}
            </Select>
          </Form.Item>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="valid_from" label="生效日期">
              <DatePicker />
            </Form.Item>
            <Form.Item name="valid_to" label="失效日期">
              <DatePicker />
            </Form.Item>
          </Space>
          <Form.Item name="sort" label="排序">
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_active" label="启用">
            <Select>
              <Option value={true}>启用</Option>
              <Option value={false}>停用</Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="生成申报单"
        open={generateVisible}
        onOk={submitGenerate}
        onCancel={() => setGenerateVisible(false)}
        okText="生成"
      >
        <Form form={generateForm} layout="vertical">
          <Form.Item name="period" label="会计期间" rules={[{ required: true, message: '请选择期间' }]}>
            <Select>
              {periods.map((p) => (
                <Option key={p.id} value={p.id}>{p.year}-{String(p.period_no).padStart(2, '0')}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="declaration_type" label="申报类型" rules={[{ required: true }]}>
            <Select>
              <Option value="output">销项税</Option>
              <Option value="input">进项税</Option>
            </Select>
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `申报单 ${detail.period_label} ${detail.type_display}` : '申报单'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={640}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="期间">{detail.period_label}</Descriptions.Item>
              <Descriptions.Item label="类型">{detail.type_display}</Descriptions.Item>
              <Descriptions.Item label="计税金额">¥{detail.taxable_amount}</Descriptions.Item>
              <Descriptions.Item label="税额">¥{detail.tax_amount}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={(DECLARATION_STATUS[detail.status] || {}).color || 'default'}>
                  {detail.status_display}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="申报时间">{detail.filed_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detail.note || '-'}</Descriptions.Item>
            </Descriptions>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.lines || []}
              columns={[
                { title: '税率码', dataIndex: 'tax_code', key: 'tax_code' },
                { title: '名称', dataIndex: 'tax_name', key: 'tax_name' },
                {
                  title: '税率', dataIndex: 'rate', key: 'rate',
                  render: (v: string) => `${(Number(v) * 100).toFixed(2)}%`,
                },
                {
                  title: '计税金额', dataIndex: 'base_amount', key: 'base_amount',
                  align: 'right' as const, render: (v: string) => `¥${v}`,
                },
                {
                  title: '税额', dataIndex: 'tax_amount', key: 'tax_amount',
                  align: 'right' as const, render: (v: string) => `¥${v}`,
                },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default TaxManagement;
