import React, { useEffect, useState } from 'react';
import {
  Alert, Button, Descriptions, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Table, Tabs, Tag, Typography, message,
} from 'antd';
import { PlusOutlined, PlayCircleOutlined, ReloadOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import Permission from '../../components/auth/Permission';
import { alertApi, userApi } from '../../services/api';

const SEVERITY: Record<string, { text: string; color: string }> = {
  info: { text: '提示', color: 'blue' },
  warning: { text: '警告', color: 'orange' },
  critical: { text: '严重', color: 'red' },
};
const STATUS: Record<string, { text: string; color: string }> = {
  open: { text: '待处理', color: 'red' },
  acknowledged: { text: '已确认', color: 'orange' },
  closed: { text: '已关闭', color: 'default' },
};
const CHANNEL: Record<string, string> = { web: '站内', email: '邮件', sms: '短信' };

const tabFromPath = (path: string) => (path.includes('/alerts/records') ? 'records' : 'rules');

const AlertCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [rules, setRules] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [users, setUsers] = useState<any[]>([]);
  const [filters, setFilters] = useState<{ status?: string; severity?: string }>({});

  const [ruleModal, setRuleModal] = useState(false);
  const [ruleForm] = Form.useForm();
  const [detail, setDetail] = useState<any>(null);
  const [recipientForm] = Form.useForm();

  const loadRules = async () => {
    setLoading(true);
    try {
      const [res, st] = await Promise.all([alertApi.rules(), alertApi.stats()]);
      setRules(res.data?.results || []);
      setStats(st.data);
    } catch (e: any) { message.error(e?.message || '加载告警规则失败'); }
    finally { setLoading(false); }
  };
  const loadAlerts = async () => {
    setLoading(true);
    try {
      const res = await alertApi.alerts(filters);
      setAlerts(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载告警记录失败'); }
    finally { setLoading(false); }
  };
  const loadUsers = async () => {
    try {
      const res = await userApi.list({ page_size: 200 });
      setUsers(res.data?.results || []);
    } catch { /* 用户列表不可用时仅影响站内接收人选择 */ }
  };

  useEffect(() => {
    if (tab === 'rules') loadRules();
    else loadAlerts();
  }, [tab, filters]);

  useEffect(() => { loadUsers(); }, []);

  const saveRule = async () => {
    const values = await ruleForm.validateFields();
    try {
      await alertApi.createRule(values);
      setRuleModal(false);
      message.success('规则已保存');
      loadRules();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '保存失败');
    }
  };

  const runRule = async (row: any) => {
    try {
      const res = await alertApi.runRule(row.id);
      const hit = res.data?.alert;
      message.success(hit ? `命中 ${res.data?.last_count} 行，已生成告警` : '未命中');
      loadRules();
      if (tab === 'records') loadAlerts();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '执行失败');
    }
  };

  const runAll = async () => {
    try {
      const res = await alertApi.runAll();
      message.success(`巡检完成，命中 ${res.data?.triggered} 条规则`);
      loadRules();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '巡检失败');
    }
  };

  const addRecipient = async () => {
    const values = await recipientForm.validateFields();
    try {
      await alertApi.addRecipient(detail.id, values);
      recipientForm.resetFields();
      message.success('接收人已添加');
      const res = await alertApi.ruleDetail(detail.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '添加失败');
    }
  };

  const toggleRule = async (row: any) => {
    try {
      await alertApi.updateRule(row.id, { is_active: !row.is_active });
      loadRules();
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };

  const acknowledge = async (row: any) => {
    try {
      await alertApi.acknowledge(row.id);
      message.success('已确认');
      loadAlerts();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '操作失败');
    }
  };

  const closeAlert = async (row: any) => {
    try {
      await alertApi.close(row.id);
      message.success('已关闭');
      loadAlerts();
    } catch (e: any) {
      message.error(e?.response?.data?.error || e?.message || '操作失败');
    }
  };

  const ruleColumns = [
    { title: '编码', dataIndex: 'code', width: 140 },
    { title: '名称', dataIndex: 'name' },
    {
      title: '级别', dataIndex: 'severity', width: 90,
      render: (v: string) => {
        const m = SEVERITY[v] || { text: v, color: 'default' };
        return <Tag color={m.color}>{m.text}</Tag>;
      },
    },
    {
      title: 'SQL', dataIndex: 'sql_text', ellipsis: true,
      render: (v: string) => <Typography.Text code style={{ fontSize: 12 }}>{v}</Typography.Text>,
    },
    { title: '去重(分)', dataIndex: 'dedup_minutes', width: 90 },
    {
      title: '上次命中', dataIndex: 'last_count', width: 90,
      render: (v: number, row: any) => (row.last_run_at ? v : '未执行'),
    },
    {
      title: '待处理', dataIndex: 'open_count', width: 80,
      render: (v: number) => (v ? <Tag color="red">{v}</Tag> : 0),
    },
    {
      title: '状态', dataIndex: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', width: 220,
      render: (_: any, row: any) => (
        <Space size="small">
          <Permission required="alert:rule:manage">
            <a onClick={() => {
              setDetail(row);
              recipientForm.resetFields();
            }}>接收人</a>
          </Permission>
          <Permission required="alert:rule:manage">
            <a onClick={() => runRule(row)}>执行</a>
          </Permission>
          <Permission required="alert:rule:manage">
            <a onClick={() => toggleRule(row)}>{row.is_active ? '停用' : '启用'}</a>
          </Permission>
        </Space>
      ),
    },
  ];

  const alertColumns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '规则', dataIndex: 'rule_code', width: 150 },
    { title: '内容', dataIndex: 'message', ellipsis: true },
    {
      title: '级别', dataIndex: 'severity', width: 90,
      render: (v: string) => {
        const m = SEVERITY[v] || { text: v, color: 'default' };
        return <Tag color={m.color}>{m.text}</Tag>;
      },
    },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: string) => {
        const m = STATUS[v] || { text: v, color: 'default' };
        return <Tag color={m.color}>{m.text}</Tag>;
      },
    },
    { title: '次数', dataIndex: 'occurrence_count', width: 70 },
    { title: '触发时间', dataIndex: 'triggered_at', width: 170 },
    { title: '确认人', dataIndex: 'acknowledged_by_name', width: 100 },
    {
      title: '操作', width: 170,
      render: (_: any, row: any) => (
        <Space size="small">
          <Permission required="alert:alert:handle">
            {row.status === 'open' && <a onClick={() => acknowledge(row)}>确认</a>}
          </Permission>
          <Permission required="alert:alert:handle">
            {row.status !== 'closed' && (
              <Popconfirm title="确认关闭该告警？" onConfirm={() => closeAlert(row)}>
                <a>关闭</a>
              </Popconfirm>
            )}
          </Permission>
          <a onClick={() => Modal.info({
            title: `${row.rule_code} 命中数据`,
            width: 720,
            content: <pre style={{ maxHeight: 400, overflow: 'auto', fontSize: 12 }}>{row.payload || '（无）'}</pre>,
          })}>数据</a>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        {stats && (
          <Space size="middle">
            <Tag color="blue">启用规则 {stats.rules}</Tag>
            <Tag color="red">待处理 {stats.open}</Tag>
            <Tag color="orange">已确认 {stats.acknowledged}</Tag>
            <Tag>已关闭 {stats.closed}</Tag>
          </Space>
        )}
      </Space>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'rules',
            label: '告警规则',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Permission required="alert:rule:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      ruleForm.resetFields();
                      ruleForm.setFieldsValue({
                        severity: 'warning', dedup_minutes: 60,
                        sql_text: 'SELECT 1 AS demo',
                      });
                      setRuleModal(true);
                    }}>新建规则</Button>
                  </Permission>
                  <Permission required="alert:rule:manage">
                    <Button icon={<PlayCircleOutlined />} onClick={runAll}>执行全部巡检</Button>
                  </Permission>
                  <Button icon={<ReloadOutlined />} onClick={loadRules}>刷新</Button>
                </Space>
                <Table
                  rowKey="id" size="small" loading={loading}
                  columns={ruleColumns as any} dataSource={rules}
                  pagination={false} scroll={{ x: 1100 }}
                />
              </>
            ),
          },
          {
            key: 'records',
            label: '告警记录',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <Select
                    allowClear placeholder="状态" style={{ width: 130 }}
                    options={Object.entries(STATUS).map(([value, m]) => ({ value, label: m.text }))}
                    onChange={(v) => setFilters((f) => ({ ...f, status: v }))}
                  />
                  <Select
                    allowClear placeholder="级别" style={{ width: 130 }}
                    options={Object.entries(SEVERITY).map(([value, m]) => ({ value, label: m.text }))}
                    onChange={(v) => setFilters((f) => ({ ...f, severity: v }))}
                  />
                  <Button icon={<ReloadOutlined />} onClick={loadAlerts}>刷新</Button>
                </Space>
                <Table
                  rowKey="id" size="small" loading={loading}
                  columns={alertColumns as any} dataSource={alerts}
                  pagination={false} scroll={{ x: 1200 }}
                />
              </>
            ),
          },
        ]}
      />

      <Modal
        title="告警规则" open={ruleModal} onOk={saveRule} onCancel={() => setRuleModal(false)}
        width={720} destroyOnClose
      >
        <Alert
          type="info" showIcon style={{ marginBottom: 12 }}
          message="规则 SQL 仅允许单条 SELECT；查询返回行即触发告警，返回 0 行表示正常。"
        />
        <Form form={ruleForm} layout="vertical">
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="code" label="规则编码" rules={[{ required: true }]} style={{ width: 220 }}>
              <Input placeholder="如 OVERDUE_AR" />
            </Form.Item>
            <Form.Item name="name" label="名称" rules={[{ required: true }]} style={{ width: 300 }}>
              <Input />
            </Form.Item>
            <Form.Item name="severity" label="级别" style={{ width: 140 }}>
              <Select options={Object.entries(SEVERITY).map(([value, m]) => ({ value, label: m.text }))} />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="说明">
            <Input maxLength={300} />
          </Form.Item>
          <Form.Item
            name="sql_text" label="SQL（仅 SELECT）" rules={[{ required: true }]}
            extra="去重窗口内相同命中数据只累加次数；关闭后再次命中生成新告警。"
          >
            <Input.TextArea rows={6} style={{ fontFamily: 'monospace' }} />
          </Form.Item>
          <Space style={{ display: 'flex' }} align="start">
            <Form.Item name="message_template" label="消息模板" style={{ width: 420 }}
              extra="可用 {count} 与首行字段，如 {count} 行，订单 {code} 逾期">
              <Input maxLength={300} />
            </Form.Item>
            <Form.Item name="dedup_minutes" label="去重窗口(分钟)" style={{ width: 160 }}>
              <InputNumber min={0} style={{ width: '100%' }} />
            </Form.Item>
          </Space>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `${detail.code} · 接收人` : '接收人'}
        open={!!detail} width={640} onClose={() => setDetail(null)}
      >
        {detail && (
          <>
            <Descriptions size="small" column={1} style={{ marginBottom: 16 }}>
              <Descriptions.Item label="名称">{detail.name}</Descriptions.Item>
              <Descriptions.Item label="SQL">
                <Typography.Text code style={{ fontSize: 12 }}>{detail.sql_text}</Typography.Text>
              </Descriptions.Item>
              <Descriptions.Item label="上次执行">
                {detail.last_run_at || '未执行'}（命中 {detail.last_count}）
              </Descriptions.Item>
            </Descriptions>
            <Space align="start" style={{ marginBottom: 12 }} wrap>
              <Form form={recipientForm} layout="inline" initialValues={{ channel: 'web' }}>
                <Form.Item name="channel">
                  <Select
                    style={{ width: 110 }}
                    options={Object.entries(CHANNEL).map(([value, label]) => ({ value, label }))}
                  />
                </Form.Item>
                <Form.Item name="user_id">
                  <Select
                    allowClear showSearch optionFilterProp="label" placeholder="站内用户"
                    style={{ width: 180 }}
                    options={users.map((u) => ({
                      value: u.id, label: u.full_name || u.username,
                    }))}
                  />
                </Form.Item>
                <Form.Item name="target">
                  <Input placeholder="邮箱/手机号（外部渠道）" style={{ width: 200 }} />
                </Form.Item>
                <Permission required="alert:rule:manage">
                  <Button type="primary" onClick={addRecipient}>添加</Button>
                </Permission>
              </Form>
            </Space>
            <Table
              rowKey="id" size="small" pagination={false}
              dataSource={detail.recipients || []}
              columns={[
                {
                  title: '渠道', dataIndex: 'channel', width: 90,
                  render: (v: string) => CHANNEL[v] || v,
                },
                { title: '用户', dataIndex: 'user_name' },
                { title: '目标', dataIndex: 'target' },
                {
                  title: '操作', width: 80,
                  render: (_: any, row: any) => (
                    <Permission required="alert:rule:manage">
                      <Popconfirm title="移除该接收人？" onConfirm={async () => {
                        await alertApi.deleteRecipient(row.id);
                        const res = await alertApi.ruleDetail(detail.id);
                        setDetail(res.data);
                      }}>
                        <a>移除</a>
                      </Popconfirm>
                    </Permission>
                  ),
                },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default AlertCenter;
