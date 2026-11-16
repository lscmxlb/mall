import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Drawer, Form, Input, InputNumber, Modal, Space, Switch, Table, Tabs,
  message,
} from 'antd';
import {
  EyeOutlined, ReloadOutlined, RollbackOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { DocStatusTag, useWarehouses } from '../../views/warehouse/common';
import { money } from '../../components/m3/common';
import { procurementMatchApi } from '../../services/m3Api';
import { accountingApi } from '../../services/api';

const PurchaseReturnManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const [allInvoices, setAllInvoices] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState('eligible');
  const [keyword, setKeyword] = useState('');

  const [returnOpen, setReturnOpen] = useState(false);
  const [source, setSource] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const load = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { direction: 'purchase' };
      if (keyword.trim()) params.search = keyword.trim();
      const res = await accountingApi.invoices(params);
      setAllInvoices(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载采购发票失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const eligible = allInvoices.filter(
    (r) => !r.is_return && r.doc_status === 'CO',
  );
  const returns = allInvoices.filter((r) => r.is_return);

  const openReturn = (record: any) => {
    setSource(record);
    form.resetFields();
    form.setFieldsValue({
      doc_date: dayjs(),
      return_stock: true,
      warehouse_id: warehouses[0]?.id,
      lines: (record.lines || []).map((l: any) => ({
        line_id: l.id,
        sku: `${l.sku_code || ''} ${l.description || l.product_name || ''}`,
        max: Number(l.quantity),
        quantity: Number(l.quantity),
      })),
    });
    setReturnOpen(true);
  };

  const submitReturn = async () => {
    const values = await form.validateFields();
    const payload = {
      lines: (values.lines || []).map((l: any) => ({ line_id: l.line_id, quantity: l.quantity })),
      warehouse_id: values.warehouse_id || null,
      doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : null,
      return_stock: values.return_stock,
      note: values.note || '',
      partner_ref: values.partner_ref || '',
    };
    try {
      const res = await procurementMatchApi.createReturn(source.id, payload);
      message.success(`退货发票 ${res.data?.doc_no || ''} 已生成`);
      setReturnOpen(false);
      load();
    } catch (e: any) {
      message.error(e?.message || '退货失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await accountingApi.invoiceDetail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载发票详情失败');
    }
  };

  const columns = (action: (record: any) => React.ReactNode) => [
    { title: '发票号', dataIndex: 'doc_no', width: 170 },
    { title: '日期', dataIndex: 'doc_date', width: 120 },
    { title: '供应商', dataIndex: 'partner_name', width: 160 },
    { title: '采购单', dataIndex: 'purchase_order_code', width: 150, render: (v: string) => v || '-' },
    { title: '金额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
    {
      title: '单据状态', dataIndex: 'doc_status', width: 110,
      render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
    },
    { title: '原发票', dataIndex: 'return_of_doc_no', width: 160, render: (v: string) => v || '-' },
    { title: '操作', key: 'action', width: 200, render: (_: any, r: any) => action(r) },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>采购退货</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            对已完成采购发票发起红字退货，可按行部分退货，可选是否退回库存
          </div>
        </div>
        <Space>
          <Input.Search
            allowClear
            style={{ width: 240 }}
            placeholder="搜索发票号/说明"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={load}
          />
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
        </Space>
      </div>

      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'eligible',
            label: `可退货发票（${eligible.length}）`,
            children: (
              <Table
                rowKey="id"
                loading={loading}
                dataSource={eligible}
                size="middle"
                pagination={{ pageSize: 20 }}
                columns={columns((record) => (
                  <Space size={0} wrap>
                    <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                    <Permission required="procurement:return:create">
                      <Button type="link" size="small" icon={<RollbackOutlined />} onClick={() => openReturn(record)}>发起退货</Button>
                    </Permission>
                  </Space>
                ))}
              />
            ),
          },
          {
            key: 'returns',
            label: `退货记录（${returns.length}）`,
            children: (
              <Table
                rowKey="id"
                loading={loading}
                dataSource={returns}
                size="middle"
                pagination={{ pageSize: 20 }}
                columns={columns((record) => (
                  <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                ))}
              />
            ),
          },
        ]}
      />

      <Modal
        title={`发起退货 · ${source?.doc_no || ''}`}
        open={returnOpen}
        onCancel={() => setReturnOpen(false)}
        onOk={submitReturn}
        width={900}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="warehouse_id" label="退货仓库">
              <select
                style={{ width: '100%', height: 32, borderRadius: 6, border: '1px solid #d9d9d9', padding: '0 8px' }}
              >
                <option value="">不指定</option>
                {warehouses.map((w: any) => <option key={w.id} value={w.id}>{w.name}</option>)}
              </select>
            </Form.Item>
            <Form.Item name="doc_date" label="退货日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="return_stock" label="退回库存" valuePropName="checked">
              <Switch />
            </Form.Item>
            <Form.Item name="partner_ref" label="供应商参考号">
              <Input />
            </Form.Item>
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
          <Form.List name="lines">
            {(fields) => (
              <Table
                dataSource={fields}
                rowKey="key"
                pagination={false}
                size="small"
                columns={[
                  {
                    title: '发票行', key: 'sku',
                    render: (_: any, field: any) => (
                      <Form.Item name={[field.name, 'sku']} style={{ marginBottom: 0 }}>
                        <Input disabled />
                      </Form.Item>
                    ),
                  },
                  {
                    title: '可退数量', key: 'max', width: 120,
                    render: (_: any, field: any) => (
                      <Form.Item name={[field.name, 'max']} style={{ marginBottom: 0 }}>
                        <InputNumber disabled style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                  {
                    title: '退货数量', key: 'quantity', width: 140,
                    render: (_: any, field: any) => (
                      <Form.Item
                        name={[field.name, 'quantity']}
                        rules={[{ required: true, message: '请填写数量' }]}
                        style={{ marginBottom: 0 }}
                      >
                        <InputNumber min={0.0001} style={{ width: '100%' }} />
                      </Form.Item>
                    ),
                  },
                ]}
              />
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={`发票 ${detail?.doc_no || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={900}
      >
        {detail && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8, marginBottom: 16 }}>
              <div>供应商：{detail.partner_name}</div>
              <div>日期：{detail.doc_date}</div>
              <div>金额：{money(detail.total_amount)}</div>
              <div>状态：<DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></div>
              <div>原发票：{detail.return_of_doc_no || '-'}</div>
              <div>采购单：{detail.purchase_order_code || '-'}</div>
            </div>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              size="small"
              pagination={false}
              columns={[
                { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                { title: '商品/说明', key: 'name', render: (_: any, r: any) => r.product_name || r.description || '-' },
                { title: '数量', dataIndex: 'quantity', width: 90 },
                { title: '单价', dataIndex: 'unit_price', width: 110, render: (v: any) => money(v) },
                { title: '金额', dataIndex: 'net_amount', width: 120, render: (v: any) => money(v) },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default PurchaseReturnManagement;