import React, { useState } from 'react';
import {
  Button, Card, DatePicker, Form, Input, InputNumber, Modal,
  Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { apiClient } from '../../services/apiClient';
import { usePagedList, UserSelect } from './shared';
import ApplyAuditTab from './ApplyAuditTab';
import TeamPerformancePanel from './TeamPerformancePanel';

const { Option } = Select;
const { TextArea } = Input;


const CustomersTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [visit, setVisit] = useState<any>(null);
  const [form] = Form.useForm();
  const [visitForm] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/distribution/salesman-customers/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    const payload = {
      ...values,
      next_revisit_time: values.next_revisit_time ? values.next_revisit_time.format('YYYY-MM-DD') : null,
    };
    try {
      if (editing?.id) {
        await apiClient.put(`/distribution/salesman-customers/${editing.id}/`, payload);
      } else {
        await apiClient.post('/distribution/salesman-customers/', payload);
      }
      message.success('客户关系已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const doVisit = async (kind: 'visit' | 'revisit') => {
    const values = await visitForm.validateFields();
    const payload: Record<string, any> = {
      follow_status: values.follow_status,
      bind_status: values.bind_status,
      visited_at: values.visited_at ? values.visited_at.toISOString() : undefined,
    };
    if (kind === 'revisit') {
      payload.next_revisit_time = values.next_revisit_time
        ? values.next_revisit_time.format('YYYY-MM-DD')
        : undefined;
    }
    try {
      await apiClient.post(`/distribution/salesman-customers/${visit.id}/${kind}/`, payload);
      message.success(kind === 'visit' ? '拜访已登记' : '回访已登记');
      setVisit(null);
      visitForm.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '登记失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增客户关系</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1400 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '业务员', dataIndex: 'salesman_username', width: 130 },
          { title: '客户', dataIndex: 'customer_username', width: 130, render: (v: string, row: any) => v || row.customer_name || '-' },
          { title: '客户名称', dataIndex: 'customer_name', width: 130 },
          { title: '手机号', dataIndex: 'customer_phone', width: 130 },
          { title: '跟进状态', dataIndex: 'follow_status', width: 100 },
          { title: '绑定状态', dataIndex: 'bind_status', width: 100 },
          { title: '拜访/回访', key: 'counts', width: 100, render: (_: any, row: any) => `${row.visit_count}/${row.revisit_count}` },
          {
            title: '下次回访', dataIndex: 'next_revisit_time', width: 120,
            render: (v: string) => v || '-',
          },
          { title: '最近拜访', dataIndex: 'last_visit_time', width: 170, render: (v: string) => v || '-' },
          {
            title: '历史客户', dataIndex: 'is_history', width: 90,
            render: (v: boolean) => <Tag color={v ? 'default' : 'blue'}>{v ? '是' : '否'}</Tag>,
          },
          {
            title: '操作', key: 'action', width: 200,
            render: (_: any, row: any) => (
              <Space>
                <Button
                  type="link"
                  size="small"
                  onClick={() => {
                    setVisit(row);
                    visitForm.resetFields();
                  }}
                >
                  拜访/回访
                </Button>
                <Button
                  type="link"
                  size="small"
                  onClick={() => {
                    setEditing(row);
                    form.setFieldsValue({
                      ...row,
                      next_revisit_time: row.next_revisit_time ? dayjs(row.next_revisit_time) : undefined,
                    });
                  }}
                >
                  编辑
                </Button>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={editing?.id ? '编辑客户关系' : '新增客户关系'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ follow_status: 0, bind_status: 0, is_history: false }}>
          <Form.Item name="salesman" label="业务员"><UserSelect style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="customer" label="客户账号"><UserSelect style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="customer_name" label="客户名称"><Input /></Form.Item>
          <Form.Item name="customer_phone" label="客户手机号" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="follow_status" label="跟进状态">
            <Select options={[0, 1, 2, 3, 4].map((v) => ({ value: v, label: `状态 ${v}` }))} />
          </Form.Item>
          <Form.Item name="bind_status" label="绑定状态">
            <Select options={[0, 1, 2, 3].map((v) => ({ value: v, label: `状态 ${v}` }))} />
          </Form.Item>
          <Form.Item name="next_revisit_time" label="下次回访日期"><DatePicker style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="is_history" label="历史客户">
            <Select><Option value={true}>是</Option><Option value={false}>否</Option></Select>
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title={`拜访/回访 - ${visit?.customer_name || visit?.customer_phone || ''}`}
        open={!!visit}
        onCancel={() => setVisit(null)}
        footer={[
          <Button key="cancel" onClick={() => setVisit(null)}>取消</Button>,
          <Button key="revisit" onClick={() => doVisit('revisit')}>登记回访</Button>,
          <Button key="visit" type="primary" onClick={() => doVisit('visit')}>登记拜访</Button>,
        ]}
        destroyOnClose
      >
        <Form form={visitForm} layout="vertical" initialValues={{ follow_status: 0, bind_status: 0 }}>
          <Form.Item name="follow_status" label="跟进状态">
            <Select options={[0, 1, 2, 3, 4].map((v) => ({ value: v, label: `状态 ${v}` }))} />
          </Form.Item>
          <Form.Item name="bind_status" label="绑定状态">
            <Select options={[0, 1, 2, 3].map((v) => ({ value: v, label: `状态 ${v}` }))} />
          </Form.Item>
          <Form.Item name="visited_at" label="发生时间"><DatePicker showTime style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="next_revisit_time" label="下次回访日期（回访时填写）">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const AccountsTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [modal, setModal] = useState<'gift' | 'recovery' | null>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/distribution/salesman-accounts/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    if (!modal) return;
    const values = await form.validateFields();
    try {
      await apiClient.post(`/distribution/salesman-accounts/${modal}/`, values);
      message.success(modal === 'gift' ? '赠品单已登记' : '回收已登记');
      setModal(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button onClick={() => { setModal('gift'); form.resetFields(); }}>登记赠品单</Button>
        <Button onClick={() => { setModal('recovery'); form.resetFields(); }}>登记欠押金桶回收</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1300 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '业务员', dataIndex: 'salesman_username', width: 130 },
          {
            title: '类型', dataIndex: 'record_type', width: 130,
            render: (v: number) => (v === 1 ? '赠品单支出' : '欠押金桶回收'),
          },
          { title: '客户', dataIndex: 'customer_name', width: 130, render: (v: string, row: any) => v || row.customer_username || '-' },
          { title: '订单号', dataIndex: 'order_sn', width: 150 },
          { title: '退款关联', dataIndex: 'refund_ref', width: 130 },
          { title: '桶数', dataIndex: 'bucket_num', width: 80 },
          { title: '欠桶', dataIndex: 'debt_bucket', width: 80 },
          { title: '赠品费', dataIndex: 'promo_fee', width: 100 },
          { title: '备注', dataIndex: 'remark', ellipsis: true },
          { title: '时间', dataIndex: 'created_at', width: 170 },
        ]}
      />
      <Modal
        title={modal === 'gift' ? '登记赠品单' : '登记欠押金桶回收'}
        open={!!modal}
        onOk={submit}
        onCancel={() => setModal(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ promo_fee: 0, division_uid: 0 }}>
          <Form.Item name="salesman" label="业务员" rules={[{ required: true }]}>
            <UserSelect style={{ width: '100%' }} />
          </Form.Item>
          {modal === 'gift' ? (
            <Form.Item name="order_id" label="订单 ID" rules={[{ required: true }]}>
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
          ) : (
            <Form.Item name="refund_id" label="退款单 ID" rules={[{ required: true }]}>
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
          )}
          <Form.Item name="customer" label="客户账号"><UserSelect style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="customer_name" label="客户名称"><Input /></Form.Item>
          {modal === 'gift' && (
            <Form.Item name="bucket_num" label="赠品桶数" rules={[{ required: true }]}>
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
          )}
          <Form.Item name="debt_bucket" label={modal === 'gift' ? '关联欠桶' : '回收欠桶'}>
            <InputNumber min={modal === 'gift' ? 0 : 1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="promo_fee" label="赠品费用"><InputNumber min={0} precision={2} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="remark" label="备注"><TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const SettingsTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/distribution/salesman-settings/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    let value = values.value;
    try {
      value = JSON.parse(values.value || '{}');
    } catch {
      message.error('value 需为合法 JSON');
      return;
    }
    try {
      if (editing?.id) {
        await apiClient.put(`/distribution/salesman-settings/${editing.id}/`, { key: values.key, value });
      } else {
        await apiClient.post('/distribution/salesman-settings/', { key: values.key, value });
      }
      message.success('业务员设置已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增设置</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '配置键', dataIndex: 'key', width: 220 },
          {
            title: '配置值', dataIndex: 'value',
            render: (v: any) => <pre style={{ margin: 0 }}>{JSON.stringify(v, null, 2)}</pre>,
          },
          {
            title: '操作', key: 'action', width: 90,
            render: (_: any, row: any) => (
              <Button
                type="link"
                size="small"
                onClick={() => {
                  setEditing(row);
                  form.setFieldsValue({ key: row.key, value: JSON.stringify(row.value, null, 2) });
                }}
              >
                编辑
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title={editing?.id ? '编辑业务员设置' : '新增业务员设置'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="key" label="配置键" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="value" label="配置值（JSON）" rules={[{ required: true }]}>
            <TextArea rows={6} placeholder='{"key": "value"}' />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WaterSalesman: React.FC = () => (
  <Card title="业务员端" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'team', label: '团队业绩', children: <TeamPerformancePanel /> },
        { key: 'customers', label: '客户拜访', children: <CustomersTab /> },
        { key: 'accounts', label: '赠品/回收', children: <AccountsTab /> },
        { key: 'spread', label: '分销申请', children: <ApplyAuditTab kind="spread" /> },
        { key: 'settings', label: '业务员设置', children: <SettingsTab /> },
      ]}
    />
  </Card>
);

export default WaterSalesman;