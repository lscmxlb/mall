import React, { useEffect, useState } from 'react';
import {
  Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch,
  Table, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { assetGroupApi } from '../../services/api';

const METHOD_OPTIONS = [
  { label: '直线法', value: 'straight_line' },
  { label: '工作量法', value: 'units' },
  { label: '双倍余额递减法', value: 'double_declining' },
  { label: '年数总和法', value: 'sum_of_years' },
];

const AssetGroupManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const load = async (p = 1, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      const res = await assetGroupApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载资产分组失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      method: 'straight_line', useful_life_months: 60, salvage_rate: 0, is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      method: record.method,
      useful_life_months: record.useful_life_months,
      salvage_rate: Number(record.salvage_rate || 0),
      note: record.note,
      is_active: record.is_active,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      ...values,
      salvage_rate: values.salvage_rate || 0,
    };
    try {
      if (editing) {
        const { code, ...rest } = payload;
        await assetGroupApi.update(editing.id, rest);
        message.success('资产分组已更新');
      } else {
        await assetGroupApi.create(payload);
        message.success('资产分组已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await assetGroupApi.remove(record.id);
      message.success('资产分组已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>资产分组</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            分组为资产卡片提供默认折旧方法、使用月数与残值率
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="asset:group:manage">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增分组</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }}>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索编码/名称"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{
          current: page, pageSize: 20, total: count, showSizeChanger: false,
          onChange: (p) => load(p),
        }}
        columns={[
          { title: '编码', dataIndex: 'code', width: 130 },
          { title: '名称', dataIndex: 'name', width: 180 },
          { title: '折旧方法', dataIndex: 'method_display', width: 110 },
          { title: '使用月数', dataIndex: 'useful_life_months', width: 100 },
          {
            title: '残值率', dataIndex: 'salvage_rate', width: 100,
            render: (v: any) => `${(Number(v || 0) * 100).toFixed(2)}%`,
          },
          {
            title: '资产数', dataIndex: 'asset_count', width: 90,
            render: (v: number) => v ?? 0,
          },
          {
            title: '状态', dataIndex: 'is_active', width: 90,
            render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>),
          },
          { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 160,
            render: (_: any, record: any) => (
              <Permission required="asset:group:manage">
                <Space size={0}>
                  <Button type="link" size="small" onClick={() => openEdit(record)}>编辑</Button>
                  <Popconfirm
                    title="删除该分组？"
                    onConfirm={() => doRemove(record)}
                    disabled={record.asset_count > 0}
                  >
                    <Button type="link" size="small" danger disabled={record.asset_count > 0}>
                      删除
                    </Button>
                  </Popconfirm>
                </Space>
              </Permission>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? '编辑资产分组' : '新增资产分组'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item
              name="code"
              label="编码"
              rules={[{ required: true, message: '请填写编码' }]}
            >
              <Input disabled={!!editing} placeholder="如 IT-EQ" />
            </Form.Item>
            <Form.Item
              name="name"
              label="名称"
              rules={[{ required: true, message: '请填写名称' }]}
            >
              <Input placeholder="如 IT 设备" />
            </Form.Item>
            <Form.Item name="method" label="折旧方法">
              <Select options={METHOD_OPTIONS} />
            </Form.Item>
            <Form.Item name="useful_life_months" label="使用月数">
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="salvage_rate" label="残值率（0~1）">
              <InputNumber min={0} max={1} step={0.01} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="is_active" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AssetGroupManagement;
