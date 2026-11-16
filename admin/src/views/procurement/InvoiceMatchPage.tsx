import React, { useEffect, useState } from 'react';
import {
  Alert, Button, DatePicker, Drawer, Form, Input, Modal, Popconfirm, Select, Space,
  Table, Tag, message,
} from 'antd';
import {
  AuditOutlined, EyeOutlined, ProfileOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { DocStatusTag } from '../../views/warehouse/common';
import { money } from '../../components/m3/common';
import { procurementMatchApi, invoiceBatchApi } from '../../services/m3Api';
import { accountingApi } from '../../services/api';

const InvoiceMatchPage: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [docStatus, setDocStatus] = useState<string | undefined>();
  const [keyword, setKeyword] = useState('');
  const [selectedKeys, setSelectedKeys] = useState<React.Key[]>([]);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [matchData, setMatchData] = useState<any>(null);
  const [matchSummary, setMatchSummary] = useState<any>(null);
  const [matchLoading, setMatchLoading] = useState(false);

  const [batchOpen, setBatchOpen] = useState(false);
  const [batchForm] = Form.useForm();

  const load = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { direction: 'purchase' };
      if (docStatus) params.doc_status = docStatus;
      if (keyword.trim()) params.search = keyword.trim();
      const res = await accountingApi.invoices(params);
      setRows((res.data?.results || []).filter((r: any) => !r.is_return));
    } catch (e: any) {
      message.error(e?.message || '加载采购发票失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [docStatus]);

  const openMatch = async (record: any) => {
    setMatchLoading(true);
    setDrawerOpen(true);
    setMatchSummary(null);
    try {
      const res = await procurementMatchApi.get(record.id);
      setMatchData(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载匹配结果失败');
    } finally {
      setMatchLoading(false);
    }
  };

  const runMatch = async (record: any) => {
    try {
      const res = await procurementMatchApi.run(record.id);
      message.success('匹配完成');
      setMatchSummary(res.data?.summary);
      setDrawerOpen(true);
      setMatchData(null);
      const detail = await procurementMatchApi.get(record.id);
      setMatchData(detail.data);
      load();
    } catch (e: any) {
      message.error(e?.message || '执行匹配失败');
    }
  };

  const openBatch = () => {
    batchForm.resetFields();
    batchForm.setFieldsValue({ doc_date: dayjs() });
    setBatchOpen(true);
  };

  const submitBatch = async () => {
    const values = await batchForm.validateFields();
    try {
      const res = await invoiceBatchApi.create({
        invoice_ids: selectedKeys.map((k) => Number(k)),
        doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : null,
        description: values.description || '',
      });
      message.success(`已生成批量发票 ${res.data?.doc_no || ''}`);
      setBatchOpen(false);
      setSelectedKeys([]);
      load();
    } catch (e: any) {
      message.error(e?.message || '生成失败');
    }
  };

  const invoice = matchData?.invoice;

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>采购发票匹配</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            三单匹配：采购订单 ↔ 收货入库 ↔ 采购发票，识别量差/价差
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
          <Permission required="procurement:batch:create">
            <Button type="primary" icon={<ProfileOutlined />} disabled={!selectedKeys.length} onClick={openBatch}>
              生成批量发票
            </Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索发票号/说明"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={load}
        />
        <Select
          allowClear
          style={{ width: 150 }}
          placeholder="单据状态"
          value={docStatus}
          options={[
            { label: '已完成', value: 'CO' },
            { label: '处理中', value: 'IP' },
            { label: '草稿', value: 'DR' },
          ]}
          onChange={setDocStatus}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        rowSelection={{ selectedRowKeys: selectedKeys, onChange: setSelectedKeys }}
        pagination={{ pageSize: 20 }}
        columns={[
          { title: '发票号', dataIndex: 'doc_no', width: 160 },
          { title: '日期', dataIndex: 'doc_date', width: 120 },
          { title: '供应商', dataIndex: 'partner_name', width: 160 },
          { title: '采购单', dataIndex: 'purchase_order_code', width: 150, render: (v: string) => v || '-' },
          { title: '金额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
          {
            title: '单据状态', dataIndex: 'doc_status', width: 110,
            render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
          },
          {
            title: '匹配状态', dataIndex: 'is_matched', width: 100,
            render: (v: boolean) => (v ? <Tag color="green">已匹配</Tag> : <Tag>未匹配</Tag>),
          },
          {
            title: '操作', key: 'action', width: 220,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Permission required="procurement:match:view">
                  <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openMatch(record)}>匹配详情</Button>
                </Permission>
                <Permission required="procurement:match:run">
                  <Popconfirm title="执行三单匹配？" onConfirm={() => runMatch(record)}>
                    <Button type="link" size="small" icon={<AuditOutlined />}>执行匹配</Button>
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
      />

      <Drawer
        title={`匹配详情 · ${invoice?.doc_no || ''}`}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        width={1000}
        loading={matchLoading}
      >
        {matchSummary && (
          <Alert
            style={{ marginBottom: 16 }}
            type={matchSummary.has_diff ? 'warning' : 'success'}
            showIcon
            message={matchSummary.has_diff
              ? `存在差异：匹配 ${matchSummary.matched_count}/${matchSummary.line_count} 行`
              : `全部完全匹配（${matchSummary.matched_count}/${matchSummary.line_count} 行）`}
          />
        )}
        {invoice && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 8, marginBottom: 16 }}>
              <div>供应商：{invoice.partner_name}</div>
              <div>日期：{invoice.doc_date}</div>
              <div>金额：{money(invoice.total_amount)}</div>
              <div>采购单：{invoice.purchase_order_code || '-'}</div>
              <div>单据状态：{invoice.doc_status_display}</div>
              <div>匹配：{invoice.is_matched ? '已匹配' : '未匹配'}</div>
            </div>

            <h4>订单行匹配（量 / 价）</h4>
            <Table
              rowKey="id"
              dataSource={matchData?.po || []}
              size="small"
              pagination={false}
              style={{ marginBottom: 16 }}
              columns={[
                { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                { title: '订购数量', dataIndex: 'ordered_quantity', width: 100 },
                { title: '已收数量', dataIndex: 'received_quantity', width: 100 },
                { title: '开票数量', dataIndex: 'invoiced_quantity', width: 100 },
                { title: '数量差异', dataIndex: 'quantity_diff', width: 100 },
                { title: '订单单价', dataIndex: 'po_unit_price', width: 100 },
                { title: '发票单价', dataIndex: 'invoice_unit_price', width: 100 },
                { title: '价差金额', dataIndex: 'price_diff_amount', width: 110 },
                {
                  title: '状态', dataIndex: 'status', width: 100,
                  render: (v: string, r: any) => (
                    <Tag color={v === 'matched' ? 'green' : 'orange'}>{r.status_display || v}</Tag>
                  ),
                },
              ]}
            />

            <h4>收货行匹配</h4>
            <Table
              rowKey="id"
              dataSource={matchData?.inv || []}
              size="small"
              pagination={false}
              columns={[
                { title: '收货数量', dataIndex: 'received_quantity', width: 110 },
                { title: '开票数量', dataIndex: 'invoiced_quantity', width: 110 },
                { title: '数量差异', dataIndex: 'quantity_diff', width: 110 },
                { title: '金额差异', dataIndex: 'amount_diff', width: 110 },
                {
                  title: '状态', dataIndex: 'status', width: 100,
                  render: (v: string, r: any) => (
                    <Tag color={v === 'matched' ? 'green' : 'orange'}>{r.status_display || v}</Tag>
                  ),
                },
                { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="生成批量发票"
        open={batchOpen}
        onCancel={() => setBatchOpen(false)}
        onOk={submitBatch}
        destroyOnClose
      >
        <div style={{ marginBottom: 12, color: '#888' }}>已选择 {selectedKeys.length} 张采购发票</div>
        <Form form={batchForm} layout="vertical">
          <Form.Item name="doc_date" label="批次日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default InvoiceMatchPage;