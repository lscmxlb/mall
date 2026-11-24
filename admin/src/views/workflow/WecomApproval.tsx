import React, { useEffect, useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';

const ACTION_MAP: Record<string, string> = {
  submit: '提交审批',
  approve: '审批通过',
  reject: '审批驳回',
  comment: '审批意见',
};

const SYNC_STATUS: Record<number, { color: string; text: string }> = {
  0: { color: 'orange', text: '待同步' },
  1: { color: 'green', text: '同步成功' },
  2: { color: 'red', text: '同步失败' },
};

const SettingsTab: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/workflow/wecom/settings/');
      setRows(res.data?.results || []);
    } catch (error: any) {
      message.error(error?.message || '获取企业微信配置失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/workflow/wecom/settings/${editing.id}/update/`, values);
      } else {
        await apiClient.post('/workflow/wecom/settings/', values);
      }
      message.success('企业微信配置已保存');
      setModalVisible(false);
      form.resetFields();
      load();
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      message.success('已复制');
    } catch {
      message.warning('复制失败，请手动选择复制');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          新增配置
        </Button>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={loading}
        dataSource={rows}
        pagination={false}
        scroll={{ x: 1100 }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '配置名称', dataIndex: 'name', width: 160 },
          { title: '企业ID', dataIndex: 'corp_id', width: 180 },
          { title: 'AgentId', dataIndex: 'agent_id', width: 110 },
          { title: '审批模板ID', dataIndex: 'template_id', width: 200, ellipsis: true },
          {
            title: '回调 Token', dataIndex: 'callback_token', width: 220,
            render: (v: string) => (
              <Space>
                <span>{v}</span>
                <Button type="link" size="small" onClick={() => copy(v)}>复制</Button>
              </Space>
            ),
          },
          {
            title: '状态', dataIndex: 'enabled', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
          },
          { title: '备注', dataIndex: 'remark', ellipsis: true },
          { title: '更新时间', dataIndex: 'updated_at', width: 170 },
          {
            title: '操作', key: 'action', width: 90,
            render: (_: any, row: any) => (
              <Button
                type="link"
                size="small"
                onClick={() => {
                  setEditing(row);
                  form.setFieldsValue(row);
                  setModalVisible(true);
                }}
              >
                编辑
              </Button>
            ),
          },
        ]}
      />
      <Card size="small" style={{ marginTop: 16 }}>
        <Space direction="vertical">
          <span>企业微信回调地址：<strong>/api/workflow/wecom/callback/</strong></span>
          <span style={{ color: '#8c8c8c' }}>
            回调需携带参数 token（上方回调 Token）与 sp_no（企业微信审批单号），可选 status（0待同步/1成功/2失败）与 message。
          </span>
        </Space>
      </Card>
      <Modal
        title={editing?.id ? '编辑企业微信配置' : '新增企业微信配置'}
        open={modalVisible}
        onOk={submit}
        onCancel={() => setModalVisible(false)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ enabled: false }}>
          <Form.Item name="name" label="配置名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="corp_id" label="企业ID"><Input /></Form.Item>
          <Form.Item name="agent_id" label="应用 AgentId"><Input /></Form.Item>
          <Form.Item name="template_id" label="审批模板ID"><Input /></Form.Item>
          <Form.Item name="enabled" label="状态">
            <Select options={[{ value: true, label: '启用' }, { value: false, label: '停用' }]} />
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const SyncTab: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [record, setRecord] = useState<number | undefined>(undefined);
  const [status, setStatus] = useState<number | undefined>(undefined);
  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiClient.get('/workflow/wecom/syncs/', { record, status });
      setRows(res.data?.results || []);
    } catch (error: any) {
      message.error(error?.message || '获取审批映射失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post('/workflow/wecom/syncs/', values);
      message.success('审批映射已创建');
      setModalVisible(false);
      form.resetFields();
      load();
    } catch (error: any) {
      message.error(error?.message || '创建失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <InputNumber
          min={1}
          placeholder="审批单 ID"
          style={{ width: 140 }}
          value={record}
          onChange={(v) => setRecord(v || undefined)}
        />
        <Select
          allowClear
          placeholder="同步状态"
          style={{ width: 130 }}
          value={status}
          onChange={setStatus}
          options={Object.entries(SYNC_STATUS).map(([value, item]) => ({ value: Number(value), label: item.text }))}
        />
        <Button type="primary" onClick={() => { setModalVisible(true); form.resetFields(); form.setFieldsValue({ action: 'submit', status: 0 }); }}>
          新增映射
        </Button>
        <Button icon={<ReloadOutlined />} onClick={load}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={loading}
        dataSource={rows}
        scroll={{ x: 1200 }}
        pagination={{ pageSize: 20 }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '审批单', dataIndex: 'record', width: 90 },
          { title: '业务单号', dataIndex: 'order_sn', width: 160 },
          { title: '企业微信审批单号', dataIndex: 'sp_no', width: 220 },
          {
            title: '动作', dataIndex: 'action', width: 110,
            render: (v: string) => ACTION_MAP[v] || v,
          },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: number) => <Tag color={SYNC_STATUS[v]?.color}>{SYNC_STATUS[v]?.text || v}</Tag>,
          },
          { title: '结果说明', dataIndex: 'message', ellipsis: true },
          { title: '更新时间', dataIndex: 'updated_at', width: 170 },
          {
            title: '回调原文', dataIndex: 'raw', width: 120,
            render: (v: any) => (
              <Popconfirm
                title={<pre style={{ maxWidth: 420, maxHeight: 300, overflow: 'auto' }}>{JSON.stringify(v || {}, null, 2)}</pre>}
                showCancel={false}
                okText="关闭"
              >
                <Button type="link" size="small">查看</Button>
              </Popconfirm>
            ),
          },
        ]}
      />
      <Modal title="新增审批映射" open={modalVisible} onOk={submit} onCancel={() => setModalVisible(false)} destroyOnClose>
        <Form form={form} layout="vertical">
          <Form.Item name="record" label="审批单 ID" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="sp_no" label="企业微信审批单号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="action" label="动作">
            <Select options={Object.entries(ACTION_MAP).map(([value, label]) => ({ value, label }))} />
          </Form.Item>
          <Form.Item name="status" label="同步状态">
            <Select options={Object.entries(SYNC_STATUS).map(([value, item]) => ({ value: Number(value), label: item.text }))} />
          </Form.Item>
          <Form.Item name="message" label="结果说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WecomApproval: React.FC = () => (
  <Card title="企业微信审批" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'settings', label: '应用配置', children: <SettingsTab /> },
        { key: 'syncs', label: '审批单映射', children: <SyncTab /> },
      ]}
    />
  </Card>
);

export default WecomApproval;