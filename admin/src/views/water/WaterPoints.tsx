import React, { useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { useOptions, usePagedList, UserSelect } from './shared';

const { Option } = Select;

const RulesTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const products = useOptions('/products/');
  const list = usePagedList(
    (query) => apiClient.get('/water/ad-exchange-rules/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water/ad-exchange-rules/${editing.id}/`, values);
      } else {
        await apiClient.post('/water/ad-exchange-rules/', values);
      }
      message.success('兑换规则已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const remove = async (row: any) => {
    try {
      await apiClient.delete(`/water/ad-exchange-rules/${row.id}/`);
      message.success('已删除');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增兑换规则</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '规则名称', dataIndex: 'name' },
          { title: '兑换商品', dataIndex: 'product_name' },
          { title: '消耗积分', dataIndex: 'points_cost', width: 100 },
          { title: '兑换桶数', dataIndex: 'buckets', width: 100 },
          {
            title: '每人每日上限', dataIndex: 'daily_limit', width: 120,
            render: (v: number) => (v > 0 ? v : '不限'),
          },
          { title: '排序', dataIndex: 'sort', width: 80 },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
          },
          {
            title: '操作', key: 'action', width: 130,
            render: (_: any, row: any) => (
              <Space>
                <Button type="link" size="small" onClick={() => { setEditing(row); form.setFieldsValue(row); }}>编辑</Button>
                <Popconfirm title="确认删除该规则？" onConfirm={() => remove(row)}>
                  <Button type="link" size="small" danger>删除</Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={editing?.id ? '编辑兑换规则' : '新增兑换规则'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ buckets: 1, daily_limit: 0, status: true, sort: 0 }}>
          <Form.Item name="name" label="规则名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="product" label="兑换商品" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={products.map((row) => ({ value: row.id, label: row.title }))}
            />
          </Form.Item>
          <Form.Item name="points_cost" label="消耗积分" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="buckets" label="兑换桶数" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="daily_limit" label="每人每日上限" tooltip="0 表示不限">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="sort" label="排序"><InputNumber min={0} style={{ width: '100%' }} /></Form.Item>
          <Form.Item name="status" label="状态">
            <Select><Option value={true}>启用</Option><Option value={false}>停用</Option></Select>
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const ExchangeTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const rules = useOptions('/water/ad-exchange-rules/');
  const list = usePagedList(
    (query) => apiClient.get('/water/ad-exchange-records/', query),
    {},
    reloadToken,
  );

  const exchange = async () => {
    const values = await form.validateFields();
    setSubmitting(true);
    try {
      await apiClient.post('/water/ad-exchange/', values);
      message.success('兑换成功，水票已到账');
      form.resetFields(['user']);
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '兑换失败');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <Form form={form} layout="inline" style={{ marginBottom: 16 }} onFinish={exchange}>
        <Form.Item name="rule" label="兑换规则" rules={[{ required: true }]}>
          <Select
            style={{ width: 280 }}
            options={rules
              .filter((row) => row.status)
              .map((row) => ({
                value: row.id,
                label: `${row.name}（${row.points_cost} 积分 / ${row.buckets} 桶）`,
              }))}
          />
        </Form.Item>
        <Form.Item name="user" label="客户（留空为当前管理员）">
          <UserSelect style={{ width: 240 }} />
        </Form.Item>
        <Form.Item>
          <Button type="primary" htmlType="submit" loading={submitting}>执行兑换</Button>
        </Form.Item>
      </Form>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新记录</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        scroll={{ x: 1100 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
        columns={[
          { title: 'ID', dataIndex: 'id', width: 70 },
          { title: '客户', dataIndex: 'user_name', width: 160 },
          { title: '规则', dataIndex: 'rule_name', width: 180 },
          { title: '消耗积分', dataIndex: 'points_cost', width: 100 },
          { title: '兑换桶数', dataIndex: 'buckets', width: 100 },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: number, row: any) => (
              <Tag color={v === 1 ? 'green' : v === 2 ? 'red' : 'orange'}>{row.status_display}</Tag>
            ),
          },
          { title: '操作人', dataIndex: 'operator', width: 130 },
          { title: '备注', dataIndex: 'remark', ellipsis: true },
          { title: '创建时间', dataIndex: 'created_at', width: 180 },
        ]}
      />
    </div>
  );
};

const WaterPoints: React.FC = () => (
  <Card title="积分换水" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'rules', label: '兑换规则', children: <RulesTab /> },
        { key: 'exchange', label: '兑换记录', children: <ExchangeTab /> },
      ]}
    />
  </Card>
);

export default WaterPoints;