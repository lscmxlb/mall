import React, { useEffect, useState } from 'react';
import {
  Button, Card, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tag, Tooltip, message,
} from 'antd';
import { BarChartOutlined, DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { accountingApi, orgApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

const CONTROL_META: Record<string, { label: string; color: string }> = {
  off: { label: '不控制', color: 'default' },
  warn: { label: '预警', color: 'orange' },
  block: { label: '拦截', color: 'red' },
};

const STATUS_META: Record<string, { label: string; color: string }> = {
  draft: { label: '草稿', color: 'default' },
  active: { label: '启用', color: 'green' },
  closed: { label: '已关闭', color: 'blue' },
};

const BudgetManagement: React.FC = () => {
  const [data, setData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [year, setYear] = useState<number | undefined>(new Date().getFullYear());
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [accounts, setAccounts] = useState<any[]>([]);
  const [orgs, setOrgs] = useState<any[]>([]);

  const [editOpen, setEditOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [execOpen, setExecOpen] = useState(false);
  const [execution, setExecution] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);

  const fetchData = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (year) params.year = year;
      if (statusFilter) params.status = statusFilter;
      const res: any = await accountingApi.budgets(params);
      setData(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载预算失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [year, statusFilter]);

  useEffect(() => {
    accountingApi.accounts({ page_size: 500 })
      .then((res: any) => setAccounts(res.data?.results || res.data || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
    orgApi.list({ page_size: 200 })
      .then((res: any) => setOrgs(res.data?.results || []))
      .catch(() => { /* 下拉失败不阻塞 */ });
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      year: new Date().getFullYear(), control_mode: 'warn', lines: [{ period_no: 0, amount: 0 }],
    });
    setEditOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      year: record.year,
      control_mode: record.control_mode,
      org: record.org,
      note: record.note,
      lines: (record.lines || []).map((line: any) => ({
        account: line.account, period_no: line.period_no, amount: Number(line.amount), note: line.note,
      })),
    });
    setEditOpen(true);
  };

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      code: values.code,
      name: values.name,
      year: values.year,
      control_mode: values.control_mode,
      org: values.org ?? null,
      note: values.note || '',
      lines: (values.lines || []).map((line: any) => ({
        account: line.account,
        period_no: line.period_no ?? 0,
        amount: line.amount ?? 0,
        note: line.note || '',
      })),
    };
    try {
      if (editing) {
        await accountingApi.updateBudget(editing.id, payload);
        message.success('预算已更新');
      } else {
        await accountingApi.createBudget(payload);
        message.success('预算已创建');
      }
      setEditOpen(false);
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const runAction = async (record: any, action: 'activate' | 'close' | 'reopen') => {
    try {
      await accountingApi.budgetAction(record.id, action);
      message.success('预算状态已更新');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const remove = async (record: any) => {
    try {
      await accountingApi.deleteBudget(record.id);
      message.success('预算已删除');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openExecution = async (record: any) => {
    setExecOpen(true);
    setExecution(null);
    setAlerts([]);
    try {
      const [execRes, alertRes]: any[] = await Promise.all([
        accountingApi.budgetExecution(record.id),
        accountingApi.budgetAlerts(record.id, { limit: 50 }),
      ]);
      setExecution(execRes.data);
      setAlerts(alertRes.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载执行情况失败');
    }
  };

  const columns = [
    { title: '编码', dataIndex: 'code', key: 'code', width: 140 },
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '年度', dataIndex: 'year', key: 'year', width: 90 },
    { title: '组织', dataIndex: 'org_name', key: 'org_name', render: (v: string) => v || '全部' },
    {
      title: '控制模式', dataIndex: 'control_mode', key: 'control_mode', width: 110,
      render: (v: string) => {
        const meta = CONTROL_META[v] || { label: v, color: 'default' };
        return <Tag color={meta.color}>{meta.label}</Tag>;
      },
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (v: string) => {
        const meta = STATUS_META[v] || { label: v, color: 'default' };
        return <Tag color={meta.color}>{meta.label}</Tag>;
      },
    },
    { title: '明细条数', key: 'lines', width: 100, render: (_: any, r: any) => (r.lines || []).length },
    {
      title: '操作', key: 'action', width: 360,
      render: (_: any, record: any) => (
        <Space wrap>
          <Button type="link" size="small" icon={<BarChartOutlined />} onClick={() => openExecution(record)}>
            执行情况
          </Button>
          <Permission required="accounting:budget:manage">
            <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          {record.status === 'draft' && (
            <Permission required="accounting:budget:manage">
              <Popconfirm title="启用后预算将参与过账控制，确认？" onConfirm={() => runAction(record, 'activate')}>
                <Button type="link" size="small">启用</Button>
              </Popconfirm>
            </Permission>
          )}
          {record.status === 'active' && (
            <Permission required="accounting:budget:manage">
              <Popconfirm title="关闭后不再参与预算控制，确认？" onConfirm={() => runAction(record, 'close')}>
                <Button type="link" size="small">关闭</Button>
              </Popconfirm>
            </Permission>
          )}
          {record.status === 'closed' && (
            <Permission required="accounting:budget:manage">
              <Button type="link" size="small" onClick={() => runAction(record, 'reopen')}>重开</Button>
            </Permission>
          )}
          <Permission required="accounting:budget:manage">
            <Popconfirm title="确认删除该预算？" onConfirm={() => remove(record)}>
              <Button type="link" size="small" danger icon={<DeleteOutlined />} disabled={record.status === 'active'} />
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>预算管理</h2>
        <Permission required="accounting:budget:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建预算</Button>
        </Permission>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <InputNumber
          min={1900}
          max={9999}
          precision={0}
          value={year}
          onChange={(v) => setYear(v || undefined)}
          style={{ width: 110 }}
          placeholder="年度"
        />
        <Select
          style={{ width: 140 }}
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
        title={editing ? `编辑预算 ${editing.code}` : '新建预算'}
        open={editOpen}
        onOk={submit}
        onCancel={() => setEditOpen(false)}
        width={860}
        okText="保存"
      >
        <Form form={form} layout="vertical">
          <Space size="large" wrap>
            <Form.Item name="code" label="预算编码" rules={[{ required: true, message: '请输入编码' }]}>
              <Input style={{ width: 200 }} disabled={!!editing} />
            </Form.Item>
            <Form.Item name="name" label="预算名称" rules={[{ required: true, message: '请输入名称' }]}>
              <Input style={{ width: 240 }} />
            </Form.Item>
            <Form.Item name="year" label="预算年度" rules={[{ required: true, message: '请输入年度' }]}>
              <InputNumber min={1900} max={9999} precision={0} style={{ width: 120 }} />
            </Form.Item>
            <Form.Item name="control_mode" label="控制模式" rules={[{ required: true }]}>
              <Select style={{ width: 130 }}>
                {Object.entries(CONTROL_META).map(([key, meta]) => (
                  <Select.Option key={key} value={key}>{meta.label}</Select.Option>
                ))}
              </Select>
            </Form.Item>
            <Form.Item name="org" label="组织">
              <Select style={{ width: 180 }} allowClear placeholder="全部组织">
                {orgs.map((org) => <Select.Option key={org.id} value={org.id}>{org.name}</Select.Option>)}
              </Select>
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注">
            <Input.TextArea rows={2} />
          </Form.Item>

          <div style={{ marginBottom: 8, fontWeight: 500 }}>预算明细（期间 0 表示全年，实际 = 期间口径）</div>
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
                      <Select
                        showSearch
                        optionFilterProp="children"
                        placeholder="科目"
                        style={{ width: 300 }}
                      >
                        {accounts.map((account) => (
                          <Select.Option key={account.id} value={account.id}>
                            {account.code} {account.name}
                          </Select.Option>
                        ))}
                      </Select>
                    </Form.Item>
                    <Form.Item name={[field.name, 'period_no']} style={{ marginBottom: 0 }}>
                      <Select style={{ width: 110 }} placeholder="期间">
                        <Select.Option value={0}>全年</Select.Option>
                        {Array.from({ length: 12 }, (_, i) => (
                          <Select.Option key={i + 1} value={i + 1}>{i + 1} 月</Select.Option>
                        ))}
                      </Select>
                    </Form.Item>
                    <Form.Item
                      name={[field.name, 'amount']}
                      rules={[{ required: true, message: '请输入金额' }]}
                      style={{ marginBottom: 0 }}
                    >
                      <InputNumber min={0} precision={2} placeholder="预算金额" style={{ width: 160 }} />
                    </Form.Item>
                    <Form.Item name={[field.name, 'note']} style={{ marginBottom: 0 }}>
                      <Input placeholder="备注" style={{ width: 160 }} />
                    </Form.Item>
                    <Button type="link" danger onClick={() => removeLine(field.name)}>删除</Button>
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ period_no: 0, amount: 0 })} icon={<PlusOutlined />}>
                  添加明细
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={execution ? `预算执行 - ${execution.code} ${execution.name}` : '预算执行'}
        open={execOpen}
        onClose={() => setExecOpen(false)}
        width={880}
      >
        {!execution && <div>加载中…</div>}
        {execution && (
          <>
            <Descriptions column={3} bordered size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="年度">{execution.year}</Descriptions.Item>
              <Descriptions.Item label="组织">{execution.org || '全部'}</Descriptions.Item>
              <Descriptions.Item label="控制模式">
                {(CONTROL_META[execution.control_mode] || {}).label || execution.control_mode}
              </Descriptions.Item>
              <Descriptions.Item label="预算总额">¥{execution.totals.budget}</Descriptions.Item>
              <Descriptions.Item label="实际发生">¥{execution.totals.actual}</Descriptions.Item>
              <Descriptions.Item label="在途承诺">¥{execution.totals.committed}</Descriptions.Item>
              <Descriptions.Item label="可用余额">¥{execution.totals.available}</Descriptions.Item>
              <Descriptions.Item label="超支金额">
                <span style={{ color: Number(execution.totals.over) > 0 ? '#cf1322' : undefined }}>
                  ¥{execution.totals.over}
                </span>
              </Descriptions.Item>
            </Descriptions>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={execution.rows || []}
              columns={[
                { title: '科目', key: 'account', render: (_: any, r: any) => `${r.account_code} ${r.account_name}` },
                { title: '期间', dataIndex: 'period_no', key: 'period_no', width: 80, render: (v: number) => (v ? `${v} 月` : '全年') },
                { title: '预算', dataIndex: 'budget', key: 'budget', width: 120, render: (v: string) => `¥${v}` },
                { title: '实际', dataIndex: 'actual', key: 'actual', width: 120, render: (v: string) => `¥${v}` },
                { title: '承诺', dataIndex: 'committed', key: 'committed', width: 120, render: (v: string) => `¥${v}` },
                { title: '可用', dataIndex: 'available', key: 'available', width: 120, render: (v: string) => `¥${v}` },
                {
                  title: '使用率', dataIndex: 'used_percent', key: 'used_percent', width: 140,
                  render: (v: string, r: any) => (
                    <Tooltip title={`已用 ${v}%`}>
                      <Tag color={r.exceeded ? 'red' : Number(v) >= 90 ? 'orange' : 'green'}>{v}%</Tag>
                    </Tooltip>
                  ),
                },
              ]}
            />
            <div style={{ marginTop: 16, marginBottom: 8, fontWeight: 500 }}>预警记录</div>
            <Table
              size="small"
              rowKey="id"
              pagination={false}
              dataSource={alerts}
              locale={{ emptyText: '暂无预警' }}
              columns={[
                { title: '时间', dataIndex: 'created_at', key: 'created_at', width: 170 },
                { title: '科目', key: 'account', render: (_: any, r: any) => `${r.account_code} ${r.account_name}` },
                { title: '单据', key: 'doc', render: (_: any, r: any) => r.doc_no || r.doc_type },
                { title: '本次发生', dataIndex: 'document_amount', key: 'document_amount', width: 120 },
                { title: '超支', dataIndex: 'over_amount', key: 'over_amount', width: 120 },
                { title: '说明', dataIndex: 'message', key: 'message' },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default BudgetManagement;
