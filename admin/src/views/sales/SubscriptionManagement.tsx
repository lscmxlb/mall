import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Switch, Table, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, EyeOutlined, FileTextOutlined, PauseCircleOutlined,
  PlayCircleOutlined, PlusOutlined, ReloadOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import {
  CurrencySelect, PartnerSelect, StatusTag, money,
} from '../../components/m3/common';
import { subscriptionApi, subscriptionTypeApi } from '../../services/m3Api';

const STATUS_OPTIONS = [
  { label: '生效中', value: 'active' },
  { label: '已暂停', value: 'paused' },
  { label: '已取消', value: 'cancelled' },
  { label: '已到期', value: 'expired' },
];

const SubscriptionManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [types, setTypes] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await subscriptionApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载订阅失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    subscriptionTypeApi.list({ page_size: 200 })
      .then((res: any) => setTypes((res.data?.results || []).filter((t: any) => t.is_active)))
      .catch(() => {});
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      start_date: dayjs(),
      quantity: 1,
      auto_renew: true,
    });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      quantity: Number(record.quantity),
      end_date: record.end_date ? dayjs(record.end_date) : undefined,
      auto_renew: !!record.auto_renew,
      note: record.note,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    try {
      if (editing) {
        await subscriptionApi.update(editing.id, {
          quantity: values.quantity,
          end_date: values.end_date ? dayjs(values.end_date).format('YYYY-MM-DD') : null,
          auto_renew: !!values.auto_renew,
          note: values.note || '',
        });
        message.success('订阅已更新');
      } else {
        await subscriptionApi.create({
          partner_id: values.partner_id,
          subscription_type_id: values.subscription_type_id,
          start_date: dayjs(values.start_date).format('YYYY-MM-DD'),
          quantity: values.quantity || 1,
          end_date: values.end_date ? dayjs(values.end_date).format('YYYY-MM-DD') : null,
          auto_renew: values.auto_renew,
          currency_id: values.currency_id || null,
          note: values.note || '',
        });
        message.success('订阅已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await subscriptionApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const doAction = async (record: any, action: 'pause' | 'resume' | 'cancel' | 'bill') => {
    try {
      if (action === 'bill') {
        const res = await subscriptionApi.bill(record.id);
        message.success(
          `已开票 ${res.data?.billing?.invoice_no || ''}，`
          + `金额 ${money(res.data?.billing?.total_amount)}`,
        );
      } else {
        await subscriptionApi[action](record.id);
        message.success('操作成功');
      }
      load(page);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doDelete = async (record: any) => {
    try {
      await subscriptionApi.delete(record.id);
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
          <h2 style={{ margin: 0 }}>客户订阅</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            起租 → 按周期计费开票（生成应收）→ 暂停/恢复/取消/到期；自动续费由定时任务补计费
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="sales:subscription:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增订阅</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索编号/客户"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 140 }}
          placeholder="状态"
          value={filters.status}
          options={STATUS_OPTIONS}
          onChange={(v) => { const next = { ...filters, status: v }; setFilters(next); load(1, next); }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '订阅编号', dataIndex: 'code', width: 170 },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '客户', dataIndex: 'partner_name', width: 170 },
          { title: '订阅类型', dataIndex: 'subscription_type_name', width: 160 },
          { title: '起租日', dataIndex: 'start_date', width: 110 },
          { title: '下次计费', dataIndex: 'next_billing_date', width: 110 },
          { title: '结束日', dataIndex: 'end_date', width: 110, render: (v: string) => v || '-' },
          { title: '数量', dataIndex: 'quantity', width: 80 },
          {
            title: '每期金额', dataIndex: 'period_amount', width: 120,
            render: (v: any) => money(v),
          },
          { title: '币种', dataIndex: 'currency_code', width: 80 },
          {
            title: '自动续费', dataIndex: 'auto_renew', width: 90,
            render: (v: boolean) => (v ? '是' : '否'),
          },
          {
            title: '操作', key: 'action', width: 320,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {['active', 'paused'].includes(record.status) && (
                  <Permission required="sales:subscription:update">
                    <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                )}
                {record.status === 'active' && (
                  <>
                    <Permission required="sales:subscription:bill">
                      <Popconfirm title="为当前周期生成发票？" onConfirm={() => doAction(record, 'bill')}>
                        <Button type="link" size="small" icon={<FileTextOutlined />}>计费</Button>
                      </Popconfirm>
                    </Permission>
                    <Permission required="sales:subscription:update">
                      <Popconfirm title="暂停该订阅？" onConfirm={() => doAction(record, 'pause')}>
                        <Button type="link" size="small" icon={<PauseCircleOutlined />}>暂停</Button>
                      </Popconfirm>
                    </Permission>
                  </>
                )}
                {record.status === 'paused' && (
                  <Permission required="sales:subscription:update">
                    <Popconfirm title="恢复该订阅？" onConfirm={() => doAction(record, 'resume')}>
                      <Button type="link" size="small" icon={<PlayCircleOutlined />}>恢复</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['active', 'paused'].includes(record.status) && (
                  <Permission required="sales:subscription:cancel">
                    <Popconfirm title="取消该订阅？" onConfirm={() => doAction(record, 'cancel')}>
                      <Button type="link" size="small" icon={<StopOutlined />}>取消</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {!record.last_billed_at && (
                  <Permission required="sales:subscription:delete">
                    <Popconfirm title="确认删除该订阅？" onConfirm={() => doDelete(record)}>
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
        title={editing ? '编辑订阅' : '新增订阅'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={640}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          {!editing && (
            <>
              <Form.Item name="partner_id" label="客户" rules={[{ required: true, message: '请选择客户' }]}>
                <PartnerSelect type="customer" />
              </Form.Item>
              <Form.Item
                name="subscription_type_id" label="订阅类型"
                rules={[{ required: true, message: '请选择订阅类型' }]}
              >
                <Select
                  showSearch
                  optionFilterProp="label"
                  options={types.map((t: any) => ({
                    label: `${t.name}（${t.price}/${t.period_count}${t.period_unit_display}）`,
                    value: t.id,
                  }))}
                />
              </Form.Item>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
                <Form.Item name="start_date" label="起租日期" rules={[{ required: true }]}>
                  <DatePicker style={{ width: '100%' }} />
                </Form.Item>
                <Form.Item name="currency_id" label="币种（留空默认）">
                  <CurrencySelect />
                </Form.Item>
              </div>
            </>
          )}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="quantity" label="订阅数量">
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="end_date" label="结束日期（可空）">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.Item name="auto_renew" label="自动续费" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={`订阅 ${detail?.code || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={980}
      >
        {detail && (
          <>
            <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态">
                <StatusTag status={detail.status} display={detail.status_display} />
              </Descriptions.Item>
              <Descriptions.Item label="客户">{detail.partner_name}</Descriptions.Item>
              <Descriptions.Item label="订阅类型">{detail.subscription_type_name}</Descriptions.Item>
              <Descriptions.Item label="计费商品">{detail.product_name}</Descriptions.Item>
              <Descriptions.Item label="周期">
                每 {detail.period_count} {detail.period_unit}
              </Descriptions.Item>
              <Descriptions.Item label="数量">{detail.quantity}</Descriptions.Item>
              <Descriptions.Item label="单价">{money(detail.price)}</Descriptions.Item>
              <Descriptions.Item label="每期金额">{money(detail.period_amount)}</Descriptions.Item>
              <Descriptions.Item label="税率">{detail.tax_rate}</Descriptions.Item>
              <Descriptions.Item label="起租日">{detail.start_date}</Descriptions.Item>
              <Descriptions.Item label="下次计费">{detail.next_billing_date}</Descriptions.Item>
              <Descriptions.Item label="结束日">{detail.end_date || '-'}</Descriptions.Item>
              <Descriptions.Item label="自动续费">{detail.auto_renew ? '是' : '否'}</Descriptions.Item>
              <Descriptions.Item label="币种">{detail.currency_code || '-'}</Descriptions.Item>
              <Descriptions.Item label="创建人">{detail.created_by_name || '-'}</Descriptions.Item>
            </Descriptions>
            <Table
              rowKey="id"
              dataSource={detail.billings || []}
              pagination={false}
              size="small"
              columns={[
                { title: '期次', dataIndex: 'seq', width: 60 },
                { title: '周期开始', dataIndex: 'period_start', width: 110 },
                { title: '周期结束', dataIndex: 'period_end', width: 110 },
                { title: '不含税', dataIndex: 'amount', width: 110, render: (v: any) => money(v) },
                { title: '税额', dataIndex: 'tax_amount', width: 100, render: (v: any) => money(v) },
                { title: '价税合计', dataIndex: 'total_amount', width: 120, render: (v: any) => money(v) },
                {
                  title: '状态', dataIndex: 'status', width: 90,
                  render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
                },
                { title: '发票号', dataIndex: 'invoice_no', width: 160 },
                { title: '开票时间', dataIndex: 'invoiced_at', width: 150, render: (v: string) => (v ? dayjs(v).format('YYYY-MM-DD HH:mm') : '-') },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default SubscriptionManagement;