import React, { useEffect, useState } from 'react';
import {
  Table, Button, Drawer, Descriptions, Input, InputNumber, Select, Space, Tag, Modal, Form,
  DatePicker, message,
} from 'antd';
import { EyeOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { allocationApi, partnerApi, payableApi, receivableApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const { Option } = Select;

const STATUS_META: Record<string, { label: string; color: string }> = {
  CO: { label: '已完成', color: 'success' },
  RE: { label: '已冲销', color: 'error' },
  DR: { label: '草稿', color: 'default' },
};

const AllocationManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const [partnerFilter, setPartnerFilter] = useState<number | undefined>();
  const [partners, setPartners] = useState<any[]>([]);

  const [detailVisible, setDetailVisible] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [createVisible, setCreateVisible] = useState(false);
  const [createForm] = Form.useForm();
  const [payables, setPayables] = useState<any[]>([]);
  const [receivables, setReceivables] = useState<any[]>([]);

  const fetchData = async (p = 1, partnerId = partnerFilter) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (partnerId) params.partner_id = partnerId;
      const res = await allocationApi.list(params);
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载失败');
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchData(1);
    partnerApi.list({ is_active: 'true', page_size: 200 })
      .then((res) => setPartners(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const loadOpenDocuments = async (partnerId?: number) => {
    if (!partnerId) {
      setPayables([]);
      setReceivables([]);
      return;
    }
    try {
      const [payableRes, receivableRes] = await Promise.all([
        payableApi.list({ partner_id: partnerId, page_size: 100 }),
        receivableApi.list({ partner_id: partnerId, page_size: 100 }),
      ]);
      setPayables((payableRes.data?.results || []).filter((r: any) => r.status !== 'paid'));
      setReceivables((receivableRes.data?.results || []).filter((r: any) => r.status !== 'paid'));
    } catch {
      setPayables([]);
      setReceivables([]);
    }
  };

  const openCreate = () => {
    createForm.resetFields();
    createForm.setFieldsValue({ doc_date: dayjs() });
    setPayables([]);
    setReceivables([]);
    setCreateVisible(true);
  };

  const handleCreate = async () => {
    const values = await createForm.validateFields();
    try {
      await allocationApi.create({
        partner: values.partner,
        doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
        note: values.note || '',
        lines: [
          { payable: values.payable, amount: values.amount },
          { receivable: values.receivable, amount: values.amount },
        ],
      });
      message.success('核销单已生成');
      setCreateVisible(false);
      fetchData(page);
    } catch (e: any) {
      message.error(e?.message || '核销失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailVisible(true);
    try {
      const res = await allocationApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const columns = [
    { title: '核销单号', dataIndex: 'doc_no', key: 'doc_no', width: 170 },
    { title: '往来单位', dataIndex: 'partner_name', key: 'partner_name' },
    { title: '日期', dataIndex: 'doc_date', key: 'doc_date', width: 110 },
    {
      title: '状态', dataIndex: 'doc_status', key: 'doc_status',
      render: (v: string, r: any) => (
        <Tag color={(STATUS_META[v] || {}).color || 'default'}>{r.status_display || v}</Tag>
      ),
    },
    { title: '过账', dataIndex: 'posted', key: 'posted', render: (v: string) => (v === 'Y' ? '已过账' : v) },
    { title: '备注', dataIndex: 'note', key: 'note', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 100,
      render: (_: any, record: any) => (
        <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>核销单</h2>
        <Permission required="finance:allocation:create">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建核销</Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 220 }}
          placeholder="往来单位"
          allowClear
          showSearch
          optionFilterProp="children"
          value={partnerFilter}
          onChange={(v) => setPartnerFilter(v)}
        >
          {partners.map((p) => <Option key={p.id} value={p.id}>{p.name}</Option>)}
        </Select>
        <Button type="primary" onClick={() => fetchData(1)}>查询</Button>
        <Button icon={<ReloadOutlined />} onClick={() => { setPartnerFilter(undefined); fetchData(1, undefined); }}>重置</Button>
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Drawer
        title={detail ? `核销单 ${detail.doc_no}` : '核销单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={640}
      >
        {detail && (
          <>
            <Descriptions column={2} bordered size="small">
              <Descriptions.Item label="单号">{detail.doc_no}</Descriptions.Item>
              <Descriptions.Item label="状态">{detail.status_display}</Descriptions.Item>
              <Descriptions.Item label="往来单位">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="过账">{detail.posted === 'Y' ? '已过账' : detail.posted}</Descriptions.Item>
              <Descriptions.Item label="备注">{detail.note || '-'}</Descriptions.Item>
            </Descriptions>

            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>核销行</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={detail.lines || []}
              columns={[
                {
                  title: '单据', key: 'target',
                  render: (_: any, r: any) => (
                    `${r.payable_code ? '应付 ' : '应收 '}${r.payable_code || r.receivable_code}`
                  ),
                },
                { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: string) => `¥${v}` },
              ]}
            />
          </>
        )}
      </Drawer>

      <Modal
        title="新建核销单（应收 ↔ 应付对冲）"
        open={createVisible}
        onOk={handleCreate}
        onCancel={() => setCreateVisible(false)}
        okText="确认核销"
        width={560}
      >
        <Form
          form={createForm}
          layout="vertical"
          onValuesChange={(changed) => {
            if ('partner' in changed) {
              createForm.setFieldsValue({ payable: undefined, receivable: undefined });
              loadOpenDocuments(changed.partner);
            }
          }}
        >
          <Form.Item name="partner" label="往来单位" rules={[{ required: true, message: '请选择往来单位' }]}>
            <Select showSearch optionFilterProp="children">
              {partners.map((p) => <Option key={p.id} value={p.id}>{p.name}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="payable" label="应付单据" rules={[{ required: true, message: '请选择应付单' }]}>
            <Select showSearch optionFilterProp="children">
              {payables.map((t) => <Option key={t.id} value={t.id}>{t.code}（未付 ¥{t.outstanding}）</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="receivable" label="应收单据" rules={[{ required: true, message: '请选择应收单' }]}>
            <Select showSearch optionFilterProp="children">
              {receivables.map((t) => <Option key={t.id} value={t.id}>{t.code}（未收 ¥{t.outstanding}）</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="amount" label="核销金额（两侧相同）" rules={[{ required: true, message: '请输入金额' }]}>
            <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="doc_date" label="业务日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AllocationManagement;
