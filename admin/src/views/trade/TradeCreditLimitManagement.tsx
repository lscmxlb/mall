import React, { useEffect, useState } from 'react';
import {
  Button, Form, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, message,
} from 'antd';
import {
  DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { CurrencySelect, PartnerSelect, money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const TradeCreditLimitManagement: React.FC = () => {
  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const load = async (p = 1) => {
    setLoading(true);
    try {
      const res = await tradeApi.creditLimits({ page: p, page_size: 20 });
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载授信额度失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ status: 'active' });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      partner_id: record.partner,
      currency_id: record.currency,
      limit_amount: record.limit_amount,
      status: record.status,
    });
    setModalOpen(true);
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    try {
      await tradeApi.setCreditLimit({
        partner_id: values.partner_id,
        currency_id: values.currency_id,
        limit_amount: values.limit_amount,
        status: values.status || 'active',
      });
      message.success('授信额度已保存');
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeRow = async (record: any) => {
    try {
      await tradeApi.deleteCreditLimit(record.id);
      message.success('授信额度已删除');
      load(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 12 }}>
        <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
        <Permission required="trade:credit:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>设置授信</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        columns={[
          { title: '客户', dataIndex: 'partner_name', ellipsis: true },
          { title: '币种', dataIndex: 'currency_code', width: 90 },
          { title: '授信额度', dataIndex: 'limit_amount', align: 'right', render: money },
          { title: '已用额度', dataIndex: 'used_amount', align: 'right', render: money },
          {
            title: '可用额度', dataIndex: 'available_amount', align: 'right',
            render: (v: any) => (
              <span style={{ color: Number(v) < 0 ? '#cf1322' : undefined }}>{money(v)}</span>
            ),
          },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: string, r: any) => (
              <Tag color={v === 'active' ? 'green' : 'orange'}>{r.status_display}</Tag>
            ),
          },
          {
            title: '操作', width: 150,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:credit:manage">
                  <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(row)}>调整</Button>
                  <Popconfirm title="删除该授信记录？" onConfirm={() => removeRow(row)}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: page, total: count, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => load(p),
        }}
      />

      <Modal
        title={editing ? '调整授信额度' : '设置授信额度'}
        open={modalOpen} onCancel={() => setModalOpen(false)} onOk={submitForm}
        okText="保存" destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="partner_id" label="客户" rules={[{ required: true }]}>
            <PartnerSelect type="customer" disabled={!!editing} />
          </Form.Item>
          <Form.Item name="currency_id" label="币种" rules={[{ required: true }]}>
            <CurrencySelect />
          </Form.Item>
          <Form.Item name="limit_amount" label="授信额度" rules={[{ required: true }]}>
            <InputNumber min={0} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select options={[{ value: 'active', label: '启用' }, { value: 'suspended', label: '暂停' }]} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default TradeCreditLimitManagement;