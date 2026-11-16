import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Table, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined, RollbackOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { assetApi, assetRetirementApi } from '../../services/api';

const DOC_STATUS_META: Record<string, { color: string; text: string }> = {
  DR: { color: 'default', text: '草稿' },
  IP: { color: 'processing', text: '处理中' },
  CO: { color: 'green', text: '已完成' },
  VO: { color: 'red', text: '已作废' },
  RE: { color: 'orange', text: '已冲销' },
};

const RetirementManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [assets, setAssets] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [form] = Form.useForm();

  const load = async (p = 1) => {
    setLoading(true);
    try {
      const res = await assetRetirementApi.list({ page: p, page_size: 20 });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载处置单失败');
    } finally {
      setLoading(false);
    }
  };

  const loadAssets = async () => {
    try {
      const res = await assetApi.list({ page: 1, page_size: 200, status: 'in_service' });
      setAssets(res.data?.results || []);
    } catch {
      setAssets([]);
    }
  };

  useEffect(() => { load(1); loadAssets(); }, []);

  const openCreate = () => {
    form.resetFields();
    form.setFieldsValue({ proceeds: 0, doc_date: dayjs() });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    try {
      await assetRetirementApi.create({
        asset_id: values.asset_id,
        proceeds: values.proceeds || 0,
        doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : null,
        reason: values.reason || '',
      });
      message.success('处置单已创建');
      setModalOpen(false);
      load(1);
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const doComplete = async (record: any) => {
    try {
      await assetRetirementApi.complete(record.id);
      message.success('资产已处置并过账');
      load(page);
      loadAssets();
    } catch (e: any) {
      message.error(e?.message || '处置失败');
    }
  };

  const doVoid = async (record: any) => {
    try {
      await assetRetirementApi.void(record.id);
      message.success('处置单已冲销，资产恢复在用');
      load(page);
      loadAssets();
    } catch (e: any) {
      message.error(e?.message || '冲销失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await assetRetirementApi.remove(record.id);
      message.success('处置单已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const assetOptions = assets.map((a: any) => ({
    label: `${a.code} ${a.name}（净值 ${money(a.net_book_value)}）`,
    value: a.id,
  }));

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>资产处置</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            处置收入与账面净值差额计入资产处置损益（6115）；完成时结清资产并过账
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="asset:retirement:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增处置</Button>
          </Permission>
        </Space>
      </div>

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
          { title: '处置单号', dataIndex: 'code', width: 160 },
          { title: '资产编号', dataIndex: 'asset_code', width: 140 },
          { title: '资产名称', dataIndex: 'asset_name', width: 160 },
          { title: '处置日期', dataIndex: 'doc_date', width: 110 },
          { title: '处置收入', dataIndex: 'proceeds', width: 120, render: (v: any) => money(v) },
          {
            title: '原值/累计折旧', key: 'snapshot',
            render: (_: any, r: any) => `${money(r.cost_snapshot)} / ${money(r.accumulated_snapshot)}`,
          },
          {
            title: '处置损益', dataIndex: 'gain_loss', width: 120,
            render: (v: any) => {
              const n = Number(v || 0);
              return <span style={{ color: n >= 0 ? '#389e0d' : '#cf1322' }}>{money(n)}</span>;
            },
          },
          {
            title: '状态', dataIndex: 'doc_status', width: 100,
            render: (v: string) => (
              <Tag color={DOC_STATUS_META[v]?.color || 'default'}>
                {DOC_STATUS_META[v]?.text || v}
              </Tag>
            ),
          },
          {
            title: '操作', key: 'action', width: 200,
            render: (_: any, record: any) => (
              <Space size={0}>
                <Permission required="asset:retirement:create">
                  {record.doc_status === 'DR' && (
                    <Button type="link" size="small" onClick={() => doComplete(record)}>
                      处置
                    </Button>
                  )}
                  {record.doc_status === 'CO' && (
                    <Popconfirm title="冲销该处置单？资产将恢复在用" onConfirm={() => doVoid(record)}>
                      <Button type="link" size="small" icon={<RollbackOutlined />}>
                        冲销
                      </Button>
                    </Popconfirm>
                  )}
                  {record.doc_status === 'DR' && (
                    <Popconfirm title="删除该处置草稿？" onConfirm={() => doRemove(record)}>
                      <Button type="link" size="small" danger>删除</Button>
                    </Popconfirm>
                  )}
                </Permission>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="新增资产处置"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item
            name="asset_id" label="处置资产"
            rules={[{ required: true, message: '请选择资产' }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              options={assetOptions}
              placeholder="仅列出在用资产"
            />
          </Form.Item>
          <Form.Item name="proceeds" label="处置收入">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="doc_date" label="处置日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="reason" label="处置原因">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default RetirementManagement;
