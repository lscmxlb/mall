import React, { useState } from 'react';
import {
  Button, Drawer, Form, InputNumber, Modal, Popconfirm, Space, Table, Tag, message,
} from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import CrudPage from '../../components/m3/CrudPage';
import { CategorySelect, PartnerSelect } from '../../components/m3/common';
import { pricingApi } from '../../services/m3Api';

const TYPE_OPTIONS = [
  { label: '阶梯折扣', value: 'tiered' },
  { label: '按品类', value: 'category' },
  { label: '按客户', value: 'partner' },
];

const DiscountSchemaManagement: React.FC = () => {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [current, setCurrent] = useState<any>(null);
  const [breaks, setBreaks] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const loadBreaks = async (schemaId: number) => {
    setLoading(true);
    try {
      const res = await pricingApi.breaks(schemaId);
      const list = res.data?.results || res.data || [];
      setBreaks(Array.isArray(list) ? list : []);
    } catch (e: any) {
      message.error(e?.message || '加载折扣档失败');
    } finally {
      setLoading(false);
    }
  };

  const openBreaks = (record: any) => {
    setCurrent(record);
    setDrawerOpen(true);
    loadBreaks(record.id);
  };

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ seq: breaks.length + 1, min_qty: 0, discount_percent: 0 });
    setModalOpen(true);
  };

  const openEdit = (record: any) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      seq: record.seq,
      min_qty: Number(record.min_qty || 0),
      max_qty: record.max_qty === null ? undefined : Number(record.max_qty),
      discount_percent: Number(record.discount_percent || 0),
      category: record.category,
      partner: record.partner,
    });
    setModalOpen(true);
  };

  const submitBreak = async () => {
    const values = await form.validateFields();
    const payload = {
      ...values,
      max_qty: values.max_qty === undefined ? null : values.max_qty,
      category: values.category || null,
      partner: values.partner || null,
    };
    try {
      if (editing) {
        await pricingApi.updateBreak(editing.id, payload);
        message.success('折扣档已更新');
      } else {
        await pricingApi.createBreak(current.id, payload);
        message.success('折扣档已新增');
      }
      setModalOpen(false);
      loadBreaks(current.id);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeBreak = async (record: any) => {
    try {
      await pricingApi.deleteBreak(record.id);
      message.success('已删除');
      loadBreaks(current.id);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  return (
    <div>
      <CrudPage
        title="折扣方案"
        subtitle="阶梯/品类/客户三类折扣规则，价目表与价格行可引用"
        api={{
          list: pricingApi.discountSchemas,
          create: pricingApi.createDiscountSchema,
          update: pricingApi.updateDiscountSchema,
          delete: pricingApi.deleteDiscountSchema,
        }}
        permissionPrefix="pricing:discount"
        createLabel="新增方案"
        columns={[
          { title: '编码', dataIndex: 'code', width: 140 },
          { title: '名称', dataIndex: 'name' },
          {
            title: '折扣类型', dataIndex: 'schema_type', width: 120,
            render: (v: string) => TYPE_OPTIONS.find((o) => o.value === v)?.label || v,
          },
          { title: '折扣档数', dataIndex: 'break_count', width: 100 },
          {
            title: '状态', dataIndex: 'is_active', width: 90,
            render: (v: boolean) => <Tag color={v ? 'green' : 'red'}>{v ? '启用' : '停用'}</Tag>,
          },
          { title: '说明', dataIndex: 'description', render: (v: string) => v || '-' },
        ]}
        fields={[
          { name: 'code', label: '编码', required: true },
          { name: 'name', label: '名称', required: true },
          {
            name: 'schema_type', label: '折扣类型', type: 'select',
            options: TYPE_OPTIONS, initialValue: 'tiered', required: true,
          },
          { name: 'is_active', label: '启用', type: 'switch', initialValue: true },
          { name: 'description', label: '说明', type: 'textarea', rows: 2 },
        ]}
        filters={[{ name: 'schema_type', placeholder: '折扣类型', options: TYPE_OPTIONS }]}
        extraRowActions={(record) => (
          <Button type="link" size="small" onClick={() => openBreaks(record)}>折扣档</Button>
        )}
      />

      <Drawer
        title={`折扣档 · ${current?.name || ''}`}
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        width={760}
        extra={(
          <Permission required="pricing:discount:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增折扣档</Button>
          </Permission>
        )}
      >
        <Table
          rowKey="id"
          loading={loading}
          dataSource={breaks}
          size="small"
          pagination={false}
          columns={[
            { title: '序号', dataIndex: 'seq', width: 70 },
            { title: '起始数量', dataIndex: 'min_qty', width: 110 },
            { title: '结束数量', dataIndex: 'max_qty', width: 110, render: (v: any) => (v === null ? '不封顶' : v) },
            { title: '折扣(%)', dataIndex: 'discount_percent', width: 100 },
            { title: '品类', dataIndex: 'category_name', width: 120, render: (v: string) => v || '全部' },
            { title: '客户', dataIndex: 'partner_name', width: 140, render: (v: string) => v || '全部' },
            {
              title: '操作', key: 'action', width: 140,
              render: (_: any, record: any) => (
                <Space size={0}>
                  <Permission required="pricing:discount:update">
                    <Button type="link" size="small" onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                  <Permission required="pricing:discount:delete">
                    <Popconfirm title="确认删除该折扣档？" onConfirm={() => removeBreak(record)}>
                      <Button type="link" size="small" danger>删除</Button>
                    </Popconfirm>
                  </Permission>
                </Space>
              ),
            },
          ]}
        />
      </Drawer>

      <Modal
        title={editing ? '编辑折扣档' : '新增折扣档'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitBreak}
        width={600}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="seq" label="序号" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="min_qty" label="起始数量" rules={[{ required: true }]}>
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="max_qty" label="结束数量（留空=不封顶）">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="discount_percent" label="折扣百分比（如 5 表示减免 5%）" rules={[{ required: true }]}>
            <InputNumber min={0} max={100} precision={4} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="category" label="限定品类">
            <CategorySelect />
          </Form.Item>
          <Form.Item name="partner" label="限定客户">
            <PartnerSelect type="customer" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default DiscountSchemaManagement;