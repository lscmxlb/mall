import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Drawer, Form, Input, Modal, Popconfirm, Space, Table, Tag, message,
} from 'antd';
import {
  CheckOutlined, DeleteOutlined, EyeOutlined, PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { DocStatusTag } from '../../views/warehouse/common';
import { money } from '../../components/m3/common';
import { invoiceBatchApi } from '../../services/m3Api';
import { accountingApi } from '../../services/api';

const InvoiceBatchManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [docStatus, setDocStatus] = useState<string | undefined>();

  const [createOpen, setCreateOpen] = useState(false);
  const [invoices, setInvoices] = useState<any[]>([]);
  const [invoiceLoading, setInvoiceLoading] = useState(false);
  const [selectedKeys, setSelectedKeys] = useState<React.Key[]>([]);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const load = async (p = 1) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (keyword.trim()) params.q = keyword.trim();
      if (docStatus) params.doc_status = docStatus;
      const res = await invoiceBatchApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载批量发票失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [docStatus]);

  const openCreate = async () => {
    setCreateOpen(true);
    setSelectedKeys([]);
    form.resetFields();
    form.setFieldsValue({ doc_date: dayjs() });
    setInvoiceLoading(true);
    try {
      const res = await accountingApi.invoices({ direction: 'purchase' });
      const list = (res.data?.results || []).filter(
        (r: any) => !r.is_return && r.doc_status === 'CO',
      );
      setInvoices(list);
    } catch (e: any) {
      message.error(e?.message || '加载可开票发票失败');
    } finally {
      setInvoiceLoading(false);
    }
  };

  const submitCreate = async () => {
    if (!selectedKeys.length) {
      message.warning('请选择至少一张采购发票');
      return;
    }
    const values = await form.validateFields();
    try {
      const res = await invoiceBatchApi.create({
        invoice_ids: selectedKeys.map((k) => Number(k)),
        doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : null,
        description: values.description || '',
      });
      message.success(`批量发票 ${res.data?.doc_no || ''} 已生成`);
      setCreateOpen(false);
      load(1);
    } catch (e: any) {
      message.error(e?.message || '生成失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await invoiceBatchApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const complete = async (record: any) => {
    try {
      await invoiceBatchApi.complete(record.id);
      message.success('批次已过账');
      load(page);
      if (detail?.id === record.id) openDetail(record);
    } catch (e: any) {
      message.error(e?.message || '过账失败');
    }
  };

  const remove = async (record: any) => {
    try {
      await invoiceBatchApi.delete(record.id);
      message.success('已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>批量发票</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            将同一供应商多张采购发票合并为批次统一过账
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="procurement:batch:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建批次</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索批次号/说明"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <select
          value={docStatus || ''}
          onChange={(e) => setDocStatus(e.target.value || undefined)}
          style={{ height: 32, borderRadius: 6, border: '1px solid #d9d9d9', padding: '0 8px' }}
        >
          <option value="">全部状态</option>
          <option value="DR">草稿</option>
          <option value="CO">已完成</option>
        </select>
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '批次号', dataIndex: 'doc_no', width: 170 },
          { title: '供应商', dataIndex: 'partner_name', width: 170 },
          { title: '日期', dataIndex: 'doc_date', width: 120 },
          { title: '发票数', dataIndex: 'invoice_count', width: 90 },
          { title: '金额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
          {
            title: '状态', dataIndex: 'doc_status', width: 110,
            render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
          },
          {
            title: '过账', dataIndex: 'posted', width: 90,
            render: (v: string) => (v === 'Y' ? <Tag color="green">已过账</Tag> : '-'),
          },
          { title: '说明', dataIndex: 'description', render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 240,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.doc_status === 'DR' && (
                  <Permission required="procurement:batch:complete">
                    <Popconfirm title="确认过账该批次？" onConfirm={() => complete(record)}>
                      <Button type="link" size="small" icon={<CheckOutlined />}>过账</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.doc_status === 'DR' && (
                  <Permission required="procurement:batch:delete">
                    <Popconfirm title="确认删除该草稿批次？" onConfirm={() => remove(record)}>
                      <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="新建批量发票"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={submitCreate}
        width={900}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '180px 1fr', gap: '0 12px' }}>
            <Form.Item name="doc_date" label="批次日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="description" label="说明">
              <Input />
            </Form.Item>
          </div>
        </Form>
        <Table
          rowKey="id"
          loading={invoiceLoading}
          dataSource={invoices}
          size="small"
          pagination={{ pageSize: 8 }}
          rowSelection={{ selectedRowKeys: selectedKeys, onChange: setSelectedKeys }}
          columns={[
            { title: '发票号', dataIndex: 'doc_no', width: 160 },
            { title: '供应商', dataIndex: 'partner_name', width: 160 },
            { title: '日期', dataIndex: 'doc_date', width: 110 },
            { title: '金额', dataIndex: 'total_amount', width: 120, render: (v: any) => money(v) },
            { title: '采购单', dataIndex: 'purchase_order_code', render: (v: string) => v || '-' },
          ]}
        />
      </Modal>

      <Drawer
        title={`批量发票 ${detail?.doc_no || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={820}
      >
        {detail && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 16 }}>
              <div>供应商：{detail.partner_name}</div>
              <div>日期：{detail.doc_date}</div>
              <div>状态：<DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></div>
              <div>金额：{money(detail.total_amount)}</div>
              <div>过账：{detail.posted === 'Y' ? '已过账' : '未过账'}</div>
              <div>说明：{detail.description || '-'}</div>
            </div>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              size="small"
              pagination={false}
              columns={[
                { title: '发票号', dataIndex: 'invoice_doc_no', width: 170 },
                { title: '发票金额', dataIndex: 'invoice_total', width: 130, render: (v: any) => money(v) },
                { title: '批次金额', dataIndex: 'amount', width: 130, render: (v: any) => money(v) },
                { title: '发票状态', dataIndex: 'invoice_status', width: 100 },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default InvoiceBatchManagement;