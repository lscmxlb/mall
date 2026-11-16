import React, { useEffect, useState } from 'react';
import {
  Button, Card, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Progress, Select, Space, Table, Tag, message,
} from 'antd';
import { EditOutlined, EyeOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { currencyApi, fundApi, orgApi, partnerApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const STATUS_META: Record<string, { label: string; color: string }> = {
  active: { label: '启用', color: 'green' },
  closed: { label: '已关闭', color: 'default' },
};

const FundManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [orgs, setOrgs] = useState<any[]>([]);
  const [partners, setPartners] = useState<any[]>([]);
  const [currencies, setCurrencies] = useState<any[]>([]);

  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [usageOpen, setUsageOpen] = useState(false);
  const [usageFund, setUsageFund] = useState<any>(null);
  const [usages, setUsages] = useState<any[]>([]);

  const fetchData = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page_size: 50 };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      const res: any = await fundApi.list(params);
      setData(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载基金失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [statusFilter]);

  useEffect(() => {
    orgApi.list({ page_size: 200 })
      .then((res: any) => setOrgs(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
    partnerApi.list({ is_active: 'true', page_size: 200 })
      .then((res: any) => setPartners(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
    currencyApi.list({ page_size: 100 })
      .then((res: any) => setCurrencies(res.data?.results || res.data || []))
      .catch(() => { /* 忽略 */ });
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ total_amount: 0 });
    setEditOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      purpose: record.purpose,
      total_amount: Number(record.total_amount),
      currency: record.currency,
      org: record.org,
      partner: record.partner,
      date_range: record.date_from && record.date_to
        ? [dayjs(record.date_from), dayjs(record.date_to)]
        : undefined,
      note: record.note,
    });
    setEditOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      code: values.code,
      name: values.name,
      purpose: values.purpose || '',
      total_amount: values.total_amount,
      currency: values.currency,
      org: values.org ?? null,
      partner: values.partner ?? null,
      date_from: values.date_range?.[0]?.format('YYYY-MM-DD') ?? null,
      date_to: values.date_range?.[1]?.format('YYYY-MM-DD') ?? null,
      note: values.note || '',
    };
    try {
      if (editing) {
        await fundApi.update(editing.id, payload);
        message.success('基金已更新');
      } else {
        await fundApi.create(payload);
        message.success('基金已创建');
      }
      setEditOpen(false);
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const runAction = async (record: any, action: 'close' | 'reopen') => {
    try {
      await fundApi.action(record.id, action);
      message.success(action === 'close' ? '基金已关闭' : '基金已重开');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const remove = async (record: any) => {
    try {
      await fundApi.remove(record.id);
      message.success('基金已删除');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openUsages = async (record: any) => {
    setUsageFund(record);
    setUsageOpen(true);
    setUsages([]);
    try {
      const res: any = await fundApi.usages(record.id);
      setUsages(res.data?.results || res.data || []);
    } catch (e: any) {
      message.error(e?.message || '加载占用流水失败');
    }
  };

  const columns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 140 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    {
      title: '总额 / 已用 / 余额', key: 'amount', width: 300,
      render: (_: any, r: any) => (
        <div>
          <div>{r.currency_code} {r.total_amount} / {r.used_amount} / {r.remaining}</div>
          <Progress percent={Number(r.used_percent)} size="small" status={Number(r.used_percent) >= 100 ? 'exception' : 'normal'} />
        </div>
      ),
    },
    { title: '限定组织', dataIndex: 'org_name', key: 'org_name', render: (v: string) => v || '-' },
    { title: '限定往来单位', dataIndex: 'partner_name', key: 'partner_name', render: (v: string) => v || '-' },
    {
      title: '有效期', key: 'dates',
      render: (_: any, r: any) => (r.date_from || r.date_to ? `${r.date_from || '…'} ~ ${r.date_to || '…'}` : '不限'),
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (v: string) => {
        const meta = STATUS_META[v] || { label: v, color: 'default' };
        return <Tag color={meta.color}>{meta.label}</Tag>;
      },
    },
    {
      title: '操作', key: 'action', width: 320,
      render: (_: any, record: any) => (
        <Space wrap>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openUsages(record)}>占用流水</Button>
          <Permission required="finance:fund:manage">
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          {record.status === 'active' ? (
            <Permission required="finance:fund:manage">
              <Popconfirm title="关闭后不可再占用该基金，确认？" onConfirm={() => runAction(record, 'close')}>
                <Button type="link" size="small">关闭</Button>
              </Popconfirm>
            </Permission>
          ) : (
            <Permission required="finance:fund:manage">
              <Button type="link" size="small" onClick={() => runAction(record, 'reopen')}>重开</Button>
            </Permission>
          )}
          <Permission required="finance:fund:manage">
            <Popconfirm title="确认删除该基金？已有占用时不可删除。" onConfirm={() => remove(record)}>
              <Button type="link" size="small" danger>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>专款基金</h2>
        <Permission required="finance:fund:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建基金</Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          placeholder="编码 / 名称"
          allowClear
          style={{ width: 220 }}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onSearch={fetchData}
        />
        <Select
          style={{ width: 130 }}
          placeholder="状态"
          allowClear
          value={statusFilter}
          onChange={(v) => setStatusFilter(v)}
        >
          {Object.entries(STATUS_META).map(([key, meta]) => (
            <Select.Option key={key} value={key}>{meta.label}</Select.Option>
          ))}
        </Select>
        <Button icon={<ReloadOutlined />} onClick={fetchData}>刷新</Button>
      </Space>

      <Card>
        <Table rowKey="id" columns={columns} dataSource={data} loading={loading} pagination={false} />
      </Card>

      <Modal
        title={editing ? `编辑基金 ${editing.code}` : '新建基金'}
        open={editOpen}
        onOk={submit}
        onCancel={() => setEditOpen(false)}
        width={720}
        okText="保存"
      >
        <Form form={form} layout="vertical">
          <Space size="large" wrap>
            <Form.Item name="code" label="编码" rules={[{ required: true, message: '请输入编码' }]}>
              <Input style={{ width: 180 }} disabled={!!editing} />
            </Form.Item>
            <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
              <Input style={{ width: 240 }} />
            </Form.Item>
          </Space>
          <Form.Item name="purpose" label="用途说明">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Space size="large" wrap>
            <Form.Item name="total_amount" label="基金总额" rules={[{ required: true, message: '请输入金额' }]}>
              <InputNumber min={0.01} precision={2} style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="currency" label="币种" rules={[{ required: true, message: '请选择币种' }]}>
              <Select showSearch optionFilterProp="children" style={{ width: 150 }}>
                {currencies.map((currency) => (
                  <Select.Option key={currency.id} value={currency.id}>
                    {currency.code} {currency.name}
                  </Select.Option>
                ))}
              </Select>
            </Form.Item>
            <Form.Item name="date_range" label="有效期">
              <DatePicker.RangePicker />
            </Form.Item>
          </Space>
          <Space size="large" wrap>
            <Form.Item name="org" label="限定组织">
              <Select style={{ width: 200 }} allowClear placeholder="不限">
                {orgs.map((org) => <Select.Option key={org.id} value={org.id}>{org.name}</Select.Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="partner" label="限定往来单位">
              <Select style={{ width: 240 }} allowClear showSearch optionFilterProp="children" placeholder="不限">
                {partners.map((partner) => (
                  <Select.Option key={partner.id} value={partner.id}>{partner.name}</Select.Option>
                ))}
              </Select>
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={usageFund ? `占用流水 - ${usageFund.code} ${usageFund.name}` : '占用流水'}
        open={usageOpen}
        onClose={() => setUsageOpen(false)}
        width={720}
      >
        {usageFund && (
          <Descriptions column={2} bordered size="small" style={{ marginBottom: 16 }}>
            <Descriptions.Item label="总额">{usageFund.total_amount}</Descriptions.Item>
            <Descriptions.Item label="已使用">{usageFund.used_amount}</Descriptions.Item>
            <Descriptions.Item label="余额">{usageFund.remaining}</Descriptions.Item>
            <Descriptions.Item label="使用率">{usageFund.used_percent}%</Descriptions.Item>
          </Descriptions>
        )}
        <Table
          size="small"
          rowKey="id"
          pagination={false}
          dataSource={usages}
          locale={{ emptyText: '暂无占用' }}
          columns={[
            { title: '单号', dataIndex: 'doc_no', key: 'doc_no', width: 170 },
            { title: '付款单', dataIndex: 'payment_no', key: 'payment_no', render: (v: string) => v || '-' },
            { title: '金额', dataIndex: 'amount', key: 'amount', width: 120, render: (v: string) => `¥${v}` },
            { title: '占用日期', dataIndex: 'usage_date', key: 'usage_date', width: 120 },
            { title: '备注', dataIndex: 'note', key: 'note' },
          ]}
        />
      </Drawer>
    </div>
  );
};

export default FundManagement;
