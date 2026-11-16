import React, { useEffect, useState } from 'react';
import {
  Button, Card, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tag, message,
} from 'antd';
import { EditOutlined, PlayCircleOutlined, PlusOutlined, ReloadOutlined, RollbackOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { accountingApi, orgApi, productApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const STATUS_META: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  executed: { label: '已执行', color: 'green' },
};

const DistributionManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [accounts, setAccounts] = useState<any[]>([]);
  const [orgs, setOrgs] = useState<any[]>([]);
  const [products, setProducts] = useState<any[]>([]);

  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const fetchData = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      const res: any = await accountingApi.distributions(params);
      setData(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载分摊单失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [statusFilter]);

  useEffect(() => {
    accountingApi.accounts({ page_size: 500 })
      .then((res: any) => setAccounts(res.data?.results || res.data || []))
      .catch(() => { /* 忽略 */ });
    orgApi.list({ page_size: 200 })
      .then((res: any) => setOrgs(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
    productApi.list({ page_size: 200 })
      .then((res: any) => setProducts(res.data?.results || []))
      .catch(() => { /* 忽略 */ });
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      doc_date: dayjs(),
      lines: [
        { percentage: 50 },
        { percentage: 50 },
      ],
    });
    setEditOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      doc_date: record.doc_date ? dayjs(record.doc_date) : dayjs(),
      source_account: record.source_account,
      total_amount: Number(record.total_amount),
      org: record.org,
      description: record.description,
      lines: (record.lines || []).map((line: any) => ({
        account: line.account,
        org: line.org,
        product: line.product,
        percentage: Number(line.percentage),
        note: line.note,
      })),
    });
    setEditOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      code: values.code,
      name: values.name,
      doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
      source_account: values.source_account,
      total_amount: values.total_amount,
      org: values.org ?? null,
      description: values.description || '',
      lines: (values.lines || []).map((line: any) => ({
        account: line.account,
        org: line.org ?? null,
        product: line.product ?? null,
        percentage: line.percentage,
        note: line.note || '',
      })),
    };
    try {
      if (editing) {
        await accountingApi.updateDistribution(editing.id, payload);
        message.success('分摊单已更新');
      } else {
        await accountingApi.createDistribution(payload);
        message.success('分摊单已创建');
      }
      setEditOpen(false);
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const runAction = async (record: any, action: 'execute' | 'reset') => {
    try {
      await accountingApi.distributionAction(record.id, action);
      message.success(action === 'execute' ? '分摊已执行并生成凭证' : '分摊已重置');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    try {
      const res: any = await accountingApi.distributionDetail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const columns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 150 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '日期', dataIndex: 'doc_date', key: 'doc_date', width: 110 },
    { title: '来源科目', key: 'source', render: (_: any, r: any) => `${r.source_account_code || ''} ${r.source_account_name || ''}` },
    { title: '分摊总额', dataIndex: 'total_amount', key: 'total_amount', width: 130, render: (v: string) => `¥${v}` },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (v: string) => {
        const meta = STATUS_META[v] || { label: v, color: 'default' };
        return <Tag color={meta.color}>{meta.label}</Tag>;
      },
    },
    { title: '凭证', dataIndex: 'journal_no', key: 'journal_no', width: 170, render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 330,
      render: (_: any, record: any) => (
        <Space wrap>
          <Button type="link" size="small" onClick={() => openDetail(record)}>详情</Button>
          <Permission required="accounting:distribution:manage">
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          {record.status !== 'executed' && (
            <Permission required="accounting:distribution:run">
              <Popconfirm title="执行后将生成分摊凭证，确认？" onConfirm={() => runAction(record, 'execute')}>
                <Button type="link" size="small" icon={<PlayCircleOutlined />}>执行</Button>
              </Popconfirm>
            </Permission>
          )}
          {record.status === 'executed' && (
            <Permission required="accounting:distribution:manage">
              <Popconfirm title="重置将删除已生成的分摊凭证，确认？" onConfirm={() => runAction(record, 'reset')}>
                <Button type="link" size="small" danger icon={<RollbackOutlined />}>重置</Button>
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
        <h2>费用分摊</h2>
        <Permission required="accounting:distribution:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建分摊单</Button>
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
        title={editing ? `编辑分摊单 ${editing.code}` : '新建分摊单'}
        open={editOpen}
        onOk={submit}
        onCancel={() => setEditOpen(false)}
        width={920}
        okText="保存"
      >
        <Form form={form} layout="vertical">
          <Space size="large" wrap>
            <Form.Item name="code" label="编码" rules={[{ required: true, message: '请输入编码' }]}>
              <Input style={{ width: 180 }} disabled={!!editing} />
            </Form.Item>
            <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
              <Input style={{ width: 220 }} />
            </Form.Item>
            <Form.Item name="doc_date" label="业务日期" rules={[{ required: true }]}>
              <DatePicker />
            </Form.Item>
            <Form.Item name="total_amount" label="分摊总额" rules={[{ required: true, message: '请输入金额' }]}>
              <InputNumber min={0.01} precision={2} style={{ width: 140 }} />
            </Form.Item>
          </Space>
          <Space size="large" wrap>
            <Form.Item name="source_account" label="来源科目（贷方）" rules={[{ required: true, message: '请选择来源科目' }]}>
              <Select showSearch optionFilterProp="children" style={{ width: 320 }}>
                {accounts.map((account) => (
                  <Select.Option key={account.id} value={account.id}>{account.code} {account.name}</Select.Option>
                ))}
              </Select>
            </Form.Item>
            <Form.Item name="org" label="组织">
              <Select style={{ width: 180 }} allowClear placeholder="全部组织">
                {orgs.map((org) => <Select.Option key={org.id} value={org.id}>{org.name}</Select.Option>)}
              </Select>
            </Form.Item>
          </Space>
          <Form.Item name="description" label="说明">
            <Input.TextArea rows={2} />
          </Form.Item>

          <div style={{ marginBottom: 8, fontWeight: 500 }}>分摊明细（比例合计须为 100%）</div>
          <Form.List name="lines">
            {(fields, { add, remove: removeLine }) => (
              <>
                {fields.map((field) => (
                  <Space key={field.key} align="baseline" style={{ display: 'flex', marginBottom: 8 }} wrap>
                    <Form.Item
                      name={[field.name, 'account']}
                      rules={[{ required: true, message: '请选择科目' }]}
                      style={{ marginBottom: 0 }}
                    >
                      <Select showSearch optionFilterProp="children" placeholder="目标科目（借方）" style={{ width: 280 }}>
                        {accounts.map((account) => (
                          <Select.Option key={account.id} value={account.id}>{account.code} {account.name}</Select.Option>
                        ))}
                      </Select>
                    </Form.Item>
                    <Form.Item name={[field.name, 'org']} style={{ marginBottom: 0 }}>
                      <Select style={{ width: 150 }} allowClear placeholder="组织">
                        {orgs.map((org) => <Select.Option key={org.id} value={org.id}>{org.name}</Select.Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item name={[field.name, 'product']} style={{ marginBottom: 0 }}>
                      <Select
                        style={{ width: 170 }}
                        allowClear
                        showSearch
                        optionFilterProp="children"
                        placeholder="商品/项目"
                      >
                        {products.map((product) => (
                          <Select.Option key={product.id} value={product.id}>{product.name}</Select.Option>
                        ))}
                      </Select>
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'percentage']}
                      rules={[{ required: true, message: '请输入比例' }]}
                      style={{ marginBottom: 0 }}
                    >
                      <InputNumber min={0.01} max={100} precision={2} suffix="%" style={{ width: 120 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'note']} style={{ marginBottom: 0 }}>
                      <Input placeholder="备注" style={{ width: 140 }} />
                    </Form.Item>
                    <Button type="link" danger onClick={() => removeLine(field.name)}>删除</Button>
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ percentage: 0 })} icon={<PlusOutlined />}>
                  添加明细
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `分摊单 ${detail.code} ${detail.name}` : '分摊单详情'}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={760}
      >
        {detail && (
          <Table
            size="small"
            rowKey="id"
            pagination={false}
            dataSource={detail.lines || []}
            columns={[
              { title: '行号', dataIndex: 'line_no', key: 'line_no', width: 70 },
              { title: '目标科目', key: 'account', render: (_: any, r: any) => `${r.account_code} ${r.account_name}` },
              { title: '组织', dataIndex: 'org_name', key: 'org_name', render: (v: string) => v || '-' },
              { title: '商品', dataIndex: 'product_name', key: 'product_name', render: (v: string) => v || '-' },
              { title: '比例', dataIndex: 'percentage', key: 'percentage', width: 90, render: (v: string) => `${v}%` },
              { title: '金额', dataIndex: 'amount', key: 'amount', width: 120, render: (v: string) => `¥${v}` },
            ]}
          />
        )}
      </Drawer>
    </div>
  );
};

export default DistributionManagement;
