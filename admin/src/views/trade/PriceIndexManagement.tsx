import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tag, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, LineChartOutlined, PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import { CurrencySelect, money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const fmt = (value?: Dayjs | null) => (value ? value.format('YYYY-MM-DD') : null);

const PriceIndexManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [uoms, setUoms] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [index, setIndex] = useState<any>(null);
  const [quotes, setQuotes] = useState<any[]>([]);
  const [quoteForm] = Form.useForm();
  const [sampleRange, setSampleRange] = useState<[Dayjs, Dayjs] | null>(null);
  const [sample, setSample] = useState<any>(null);

  const uomOptions = useMemo(
    () => uoms.map((u: any) => ({ label: `${u.symbol} ${u.name}`, value: u.id })),
    [uoms],
  );

  const load = async (p = 1, q = keyword) => {
    setLoading(true);
    try {
      const res = await tradeApi.indexes({ page: p, page_size: 20, q: q.trim() || undefined });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载价格指数失败');
    } finally {
      setLoading(false);
    }
  };

  const loadMeta = async () => {
    try {
      const res = await tradeApi.meta();
      setUoms(res.data?.uoms || []);
    } catch (e: any) {
      message.error(e?.message || '加载计量单位失败');
    }
  };

  useEffect(() => {
    loadMeta();
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ source: 'manual', sampling_rule: 'average', is_active: true });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      source: record.source,
      quote_unit: record.quote_unit,
      currency_id: record.currency,
      uom_id: record.uom,
      sampling_rule: record.sampling_rule,
      is_active: record.is_active,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      code: values.code,
      name: values.name,
      source: values.source || 'manual',
      quote_unit: values.quote_unit || '',
      currency_id: values.currency_id,
      uom_id: values.uom_id,
      sampling_rule: values.sampling_rule || 'average',
      is_active: values.is_active,
    };
    try {
      if (editing) {
        await tradeApi.updateIndex(editing.id, payload);
        message.success('指数已更新');
      } else {
        await tradeApi.createIndex(payload);
        message.success('指数已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeIndex = async (record: any) => {
    try {
      await tradeApi.deleteIndex(record.id);
      message.success('指数已删除');
      load(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const loadQuotes = async (record: any) => {
    try {
      const res = await tradeApi.quotes(record.id, { page_size: 200 });
      setQuotes(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载行情失败');
    }
  };

  const openQuotes = async (record: any) => {
    setIndex(record);
    setSample(null);
    setSampleRange(null);
    setDrawerOpen(true);
    quoteForm.resetFields();
    quoteForm.setFieldsValue({ quote_date: dayjs(), status: 'confirmed' });
    await loadQuotes(record);
  };

  const submitQuote = async () => {
    if (!index) return;
    const values = await quoteForm.validateFields();
    try {
      await tradeApi.createQuote(index.id, {
        quote_date: fmt(values.quote_date),
        price: values.price,
        status: values.status || 'confirmed',
        source_ref: values.source_ref || '',
      });
      message.success('行情已保存');
      quoteForm.setFieldsValue({ price: undefined, source_ref: '' });
      await loadQuotes(index);
    } catch (e: any) {
      message.error(e?.message || '保存行情失败');
    }
  };

  const removeQuote = async (quote: any) => {
    try {
      await tradeApi.deleteQuote(quote.id);
      message.success('行情已删除');
      if (index) await loadQuotes(index);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const runSample = async () => {
    if (!index || !sampleRange) {
      message.warning('请选择采样区间');
      return;
    }
    try {
      const res = await tradeApi.sample(index.id, {
        start: sampleRange[0].format('YYYY-MM-DD'),
        end: sampleRange[1].format('YYYY-MM-DD'),
      });
      setSample(res.data);
    } catch (e: any) {
      setSample(null);
      message.error(e?.message || '采样失败');
    }
  };

  const columns = [
    { title: '指数编码', dataIndex: 'code', width: 130 },
    { title: '名称', dataIndex: 'name', ellipsis: true },
    { title: '来源', dataIndex: 'source_display', width: 110 },
    { title: '报价单位', dataIndex: 'quote_unit', width: 110 },
    { title: '币种', dataIndex: 'currency_code', width: 80 },
    { title: '单位', dataIndex: 'uom_symbol', width: 80 },
    { title: '采样规则', dataIndex: 'sampling_rule', width: 100 },
    {
      title: '启用', dataIndex: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', width: 220, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Space size={4}>
          <Button size="small" icon={<LineChartOutlined />} onClick={() => openQuotes(row)}>行情</Button>
          <Permission required="trade:index:manage">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(row)}>编辑</Button>
          </Permission>
          <Permission required="trade:index:manage">
            <Popconfirm title="删除该指数及其行情？" onConfirm={() => removeIndex(row)}>
              <Button size="small" danger icon={<DeleteOutlined />} />
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear placeholder="编码/名称" style={{ width: 240 }}
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
        <Permission required="trade:index:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建指数</Button>
        </Permission>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        columns={columns}
        dataSource={rows}
        scroll={{ x: 1000 }}
        pagination={{
          current: page, total: count, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => load(p),
        }}
      />

      <Modal
        title={editing ? `编辑指数 ${editing.code}` : '新建价格指数'}
        open={modalOpen} onCancel={() => setModalOpen(false)} onOk={submitForm}
        okText="保存" destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="code" label="指数编码" rules={[{ required: true }]}>
            <Input placeholder="如 CCI5500" />
          </Form.Item>
          <Form.Item name="name" label="指数名称" rules={[{ required: true }]}>
            <Input placeholder="如 动力煤 5500 指数" />
          </Form.Item>
          <Space size={12} wrap>
            <Form.Item name="source" label="来源" style={{ width: 150 }}>
              <Select options={[{ value: 'manual', label: '手工录入' }, { value: 'api', label: '行情 API' }]} />
            </Form.Item>
            <Form.Item name="quote_unit" label="报价单位" style={{ width: 150 }}>
              <Input placeholder="元/吨" />
            </Form.Item>
            <Form.Item name="currency_id" label="币种" rules={[{ required: true }]} style={{ width: 140 }}>
              <CurrencySelect />
            </Form.Item>
            <Form.Item name="uom_id" label="计量单位" rules={[{ required: true }]} style={{ width: 140 }}>
              <Select options={uomOptions} showSearch optionFilterProp="label" />
            </Form.Item>
            <Form.Item name="sampling_rule" label="采样规则" style={{ width: 150 }}>
              <Select options={[{ value: 'average', label: '窗口均价' }]} />
            </Form.Item>
            <Form.Item name="is_active" label="启用" style={{ width: 100 }}>
              <Select options={[{ value: true, label: '是' }, { value: false, label: '否' }]} />
            </Form.Item>
          </Space>
        </Form>
      </Modal>

      <Drawer
        title={index ? `指数行情 · ${index.code} ${index.name}` : '指数行情'}
        open={drawerOpen} width={820} onClose={() => setDrawerOpen(false)}
      >
        {index && (
          <>
            <Permission required="trade:index:manage">
              <Form form={quoteForm} layout="inline" style={{ marginBottom: 16 }}>
                <Form.Item name="quote_date" rules={[{ required: true }]}>
                  <DatePicker placeholder="报价日" />
                </Form.Item>
                <Form.Item name="price" rules={[{ required: true }]}>
                  <InputNumber min={0} precision={6} placeholder="价格" />
                </Form.Item>
                <Form.Item name="status">
                  <Select style={{ width: 110 }} options={[
                    { value: 'confirmed', label: '已确认' },
                    { value: 'draft', label: '草稿' },
                    { value: 'voided', label: '作废' },
                  ]} />
                </Form.Item>
                <Form.Item name="source_ref">
                  <Input placeholder="来源引用" />
                </Form.Item>
                <Button type="primary" onClick={submitQuote}>保存行情</Button>
              </Form>
            </Permission>

            <Table
              rowKey="id" size="small" pagination={{ pageSize: 10 }}
              dataSource={quotes}
              columns={[
                { title: '报价日', dataIndex: 'quote_date', width: 120 },
                { title: '价格', dataIndex: 'price', align: 'right', render: money },
                {
                  title: '状态', dataIndex: 'status', width: 100,
                  render: (v, r: any) => (
                    <Tag color={v === 'confirmed' ? 'green' : v === 'draft' ? 'orange' : 'default'}>
                      {r.status_display}
                    </Tag>
                  ),
                },
                { title: '来源引用', dataIndex: 'source_ref' },
                {
                  title: '操作', width: 80,
                  render: (_: any, row: any) => (
                    <Permission required="trade:index:manage">
                      <Popconfirm title="删除该行情？" onConfirm={() => removeQuote(row)}>
                        <Button size="small" danger icon={<DeleteOutlined />} />
                      </Popconfirm>
                    </Permission>
                  ),
                },
              ]}
            />

            <div style={{ marginTop: 16 }}>
              <Space wrap>
                <DatePicker.RangePicker
                  value={sampleRange}
                  onChange={(value) => setSampleRange(value as [Dayjs, Dayjs] | null)}
                />
                <Button onClick={runSample}>计算窗口均价</Button>
              </Space>
              {sample && (
                <div style={{ marginTop: 8 }}>
                  采样 {sample.quote_count} 条，均价
                  <strong style={{ marginLeft: 6 }}>{money(sample.average)}</strong>
                </div>
              )}
            </div>
          </>
        )}
      </Drawer>
    </div>
  );
};

export default PriceIndexManagement;