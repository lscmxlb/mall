import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Form, InputNumber, Modal, Popconfirm, Select, Space, Table,
  Tag, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import { CurrencySelect, PartnerSelect, money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const fmt = (value?: Dayjs | null) => (value ? value.format('YYYY-MM-DD') : null);
const day = (value?: string | null) => (value ? dayjs(value) : undefined);

const TradeAgreementManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [meta, setMeta] = useState<any>({});

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const skuOptions = useMemo(
    () => (meta.skus || []).map((s: any) => ({
      label: `${s.code} ${s.name}`, value: s.id,
    })),
    [meta],
  );
  const uomOptions = useMemo(
    () => (meta.uoms || []).map((u: any) => ({
      label: `${u.symbol} ${u.name}`, value: u.id,
    })),
    [meta],
  );

  const load = async (p = 1) => {
    setLoading(true);
    try {
      const res = await tradeApi.agreements({ page: p, page_size: 20 });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载协议价失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    tradeApi.meta().then((res) => setMeta(res.data || {}))
      .catch((e: any) => message.error(e?.message || '加载基础资料失败'));
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ min_qty: 0, valid_from: dayjs(), is_active: true });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      partner_id: record.partner,
      sku_id: record.sku,
      uom_id: record.uom,
      price: record.price,
      min_qty: record.min_qty,
      currency_id: record.currency,
      valid_from: day(record.valid_from),
      valid_to: day(record.valid_to),
      is_active: record.is_active,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      partner_id: values.partner_id,
      sku_id: values.sku_id,
      uom_id: values.uom_id,
      price: values.price,
      min_qty: values.min_qty ?? 0,
      currency_id: values.currency_id,
      valid_from: fmt(values.valid_from),
      valid_to: fmt(values.valid_to),
      is_active: values.is_active,
    };
    try {
      if (editing) {
        await tradeApi.updateAgreement(editing.id, payload);
        message.success('协议价已更新');
      } else {
        await tradeApi.createAgreement(payload);
        message.success('协议价已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeRow = async (record: any) => {
    try {
      await tradeApi.deleteAgreement(record.id);
      message.success('协议价已删除');
      load(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 12 }}>
        <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
        <Permission required="trade:agreement:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建协议价</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        columns={[
          { title: '客户', dataIndex: 'partner_name', ellipsis: true },
          { title: '物料', render: (_, r: any) => `${r.sku_code} ${r.sku_name}`, ellipsis: true },
          { title: '单位', dataIndex: 'uom_symbol', width: 80 },
          { title: '协议价', dataIndex: 'price', align: 'right', render: (v, r: any) => `${r.currency_code} ${money(v)}` },
          { title: '起订量', dataIndex: 'min_qty', align: 'right', width: 110, render: money },
          {
            title: '有效期', width: 200,
            render: (_, r: any) => `${r.valid_from} ~ ${r.valid_to || '长期'}`,
          },
          {
            title: '启用', dataIndex: 'is_active', width: 80,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
          },
          {
            title: '操作', width: 150,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:agreement:manage">
                  <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(row)}>编辑</Button>
                  <Popconfirm title="删除该协议价？" onConfirm={() => removeRow(row)}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: page, total: count, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => load(p),
        }}
      />

      <Modal
        title={editing ? '编辑协议价' : '新建协议价'}
        open={modalOpen} onCancel={() => setModalOpen(false)} onOk={submitForm}
        okText="保存" destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="partner_id" label="客户" rules={[{ required: true }]}>
            <PartnerSelect type="customer" />
          </Form.Item>
          <Form.Item name="sku_id" label="物料" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={skuOptions} />
          </Form.Item>
          <Space size={12} wrap>
            <Form.Item name="uom_id" label="单位" rules={[{ required: true }]} style={{ width: 150 }}>
              <Select showSearch optionFilterProp="label" options={uomOptions} />
            </Form.Item>
            <Form.Item name="price" label="协议价" rules={[{ required: true }]} style={{ width: 140 }}>
              <InputNumber min={0} precision={6} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="min_qty" label="起订量" style={{ width: 140 }}>
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="currency_id" label="币种" rules={[{ required: true }]} style={{ width: 140 }}>
              <CurrencySelect />
            </Form.Item>
            <Form.Item name="valid_from" label="生效日期" rules={[{ required: true }]} style={{ width: 150 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="valid_to" label="失效日期" style={{ width: 150 }}>
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="is_active" label="启用" style={{ width: 100 }}>
              <Select options={[{ value: true, label: '是' }, { value: false, label: '否' }]} />
            </Form.Item>
          </Space>
        </Form>
      </Modal>
    </div>
  );
};

export default TradeAgreementManagement;