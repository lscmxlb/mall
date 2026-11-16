import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Select, Space,
  DatePicker, Drawer, Descriptions,
} from 'antd';
import { PlusOutlined, ReloadOutlined, CheckOutlined, StopOutlined, EyeOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { warehouseApi } from '../../services/api';
import { SkuSelect, DocStatusTag, useWarehouses } from './common';

const { Option } = Select;

const InventoryManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const [data, setData] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});

  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();

  const [detail, setDetail] = useState<any>(null);
  const [detailVisible, setDetailVisible] = useState(false);
  const [counted, setCounted] = useState<Record<number, number>>({});
  const [saving, setSaving] = useState(false);

  const fetchData = async (p = page) => {
    setLoading(true);
    try {
      const res = await warehouseApi.inventories({ page: p, page_size: 20, ...filters });
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载盘点单失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(1); }, [filters]);

  const loadDetail = async (record: any) => {
    try {
      const res = await warehouseApi.inventoryDetail(record.id);
      setDetail(res.data);
      const map: Record<number, number> = {};
      (res.data?.lines || []).forEach((line: any) => { map[line.id] = line.counted_quantity; });
      setCounted(map);
      setDetailVisible(true);
    } catch (e: any) {
      message.error(e?.message || '加载盘点单失败');
    }
  };

  const openCreate = () => {
    form.resetFields();
    form.setFieldsValue({ doc_date: dayjs(), lines: [{ counted_quantity: 0 }] });
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    const payload = {
      warehouse_id: values.warehouse_id,
      doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
      description: values.description || '',
      lines: (values.lines || []).map((line: any) => ({
        sku_id: line.sku_id,
        quantity: line.counted_quantity,
        counted_quantity: line.counted_quantity,
        locator_id: line.locator_id || null,
        lot_id: line.lot_id || null,
      })),
    };
    try {
      const res = await warehouseApi.createInventory(payload);
      message.success('盘点单已创建，账面数量已冻结');
      setModalVisible(false);
      fetchData(1);
      if (res.data) loadDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '创建失败');
    }
  };

  const saveLines = async () => {
    if (!detail) return;
    setSaving(true);
    try {
      const res = await warehouseApi.updateInventoryLines(detail.id, {
        lines: Object.entries(counted).map(([lineId, value]) => ({ line_id: Number(lineId), counted_quantity: value })),
      });
      setDetail(res.data);
      message.success('实盘数量已保存');
      fetchData();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
    setSaving(false);
  };

  const doAction = (record: any, action: string, label: string) => {
    Modal.confirm({
      title: `确认${label}盘点单 ${record.doc_no}？`,
      onOk: async () => {
        try {
          if (action === 'complete') await warehouseApi.completeInventory(record.id);
          else await warehouseApi.inventoryAction(record.id, action);
          message.success(`${label}成功`);
          setDetailVisible(false);
          fetchData();
        } catch (e: any) {
          message.error(e?.message || `${label}失败`);
        }
      },
    });
  };

  const columns = [
    { title: '盘点单号', dataIndex: 'doc_no', key: 'doc_no' },
    { title: '盘点日期', dataIndex: 'doc_date', key: 'doc_date' },
    { title: '仓库', dataIndex: 'warehouse_name', key: 'warehouse_name' },
    { title: '摘要', dataIndex: 'description', key: 'description', ellipsis: true },
    {
      title: '状态', dataIndex: 'doc_status', key: 'doc_status',
      render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
    },
    { title: '冻结时间', dataIndex: 'frozen_at', key: 'frozen_at', render: (v: string) => v || '-' },
    {
      title: '操作', key: 'action', width: 260,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => loadDetail(record)}>详情/录入</Button>
          {record.doc_status === 'DR' && (
            <Button type="link" size="small" icon={<CheckOutlined />} onClick={() => doAction(record, 'complete', '完成')}>完成</Button>
          )}
          {record.doc_status === 'CO' && (
            <Button type="link" size="small" danger icon={<StopOutlined />} onClick={() => doAction(record, 'void', '作废')}>作废</Button>
          )}
        </Space>
      ),
    },
  ];

  const lineColumns = [
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '库位', dataIndex: 'locator_code', key: 'locator_code', render: (v: string) => v || '-' },
    { title: '批次', dataIndex: 'lot_code', key: 'lot_code', render: (v: string) => v || '-' },
    { title: '账面数量', dataIndex: 'book_quantity', key: 'book_quantity' },
    {
      title: '实盘数量', dataIndex: 'counted_quantity', key: 'counted_quantity',
      render: (v: number, record: any) => (
        detail?.doc_status === 'DR' ? (
          <InputNumber
            min={0}
            precision={0}
            value={counted[record.id] ?? v}
            onChange={(value) => setCounted((prev) => ({ ...prev, [record.id]: Number(value || 0) }))}
            style={{ width: 100 }}
          />
        ) : v
      ),
    },
    {
      title: '差异', key: 'difference',
      render: (_: any, record: any) => {
        const countedValue = detail?.doc_status === 'DR' ? counted[record.id] ?? record.counted_quantity : record.counted_quantity;
        const diff = (countedValue || 0) - (record.book_quantity || 0);
        return diff === 0 ? '0' : <span style={{ color: diff > 0 ? '#389e0d' : '#cf1322' }}>{diff > 0 ? `+${diff}` : diff}</span>;
      },
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>库存盘点</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => fetchData()}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增盘点单</Button>
        </Space>
      </div>

      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="状态" style={{ width: 130 }} onChange={(v) => setFilters((f) => ({ ...f, doc_status: v }))}>
          <Option value="DR">草稿</Option>
          <Option value="CO">已完成</Option>
          <Option value="VO">已作废</Option>
          <Option value="RE">已冲销</Option>
        </Select>
        <Select allowClear placeholder="仓库" style={{ width: 170 }} onChange={(v) => setFilters((f) => ({ ...f, warehouse_id: v }))}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
      </Space>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ current: page, pageSize: 20, total: count, onChange: (p) => fetchData(p) }}
      />

      <Modal
        title="新增盘点单"
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={900}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Space size="large" wrap>
            <Form.Item name="warehouse_id" label="盘点仓库" rules={[{ required: true, message: '请选择仓库' }]}>
              <Select style={{ width: 200 }}>
                {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="doc_date" label="盘点日期" rules={[{ required: true }]}>
              <DatePicker />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="摘要">
            <Input />
          </Form.Item>
          <div style={{ color: '#888', marginBottom: 8 }}>
            创建时自动冻结账面数量；实盘数量可在详情中继续修改，完成后按差异生成盘盈/盘亏流水。
          </div>
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...rest }) => (
                  <Space key={key} style={{ display: 'flex', marginBottom: 8 }} align="baseline">
                    <Form.Item {...rest} name={[name, 'sku_id']} rules={[{ required: true, message: '请选择 SKU' }]} style={{ width: 320 }}>
                      <SkuSelect />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'counted_quantity']} rules={[{ required: true, message: '实盘数量' }]}>
                      <InputNumber min={0} precision={0} placeholder="实盘数量" style={{ width: 120 }} />
                    </Form.Item>
                    {fields.length > 1 && <Button type="link" danger onClick={() => remove(name)}>删除</Button>}
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ counted_quantity: 0 })} icon={<PlusOutlined />} style={{ width: 200 }}>
                  添加明细
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `盘点单 ${detail.doc_no}` : '盘点单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={1000}
        extra={detail && detail.doc_status === 'DR' ? (
          <Space>
            <Button onClick={saveLines} loading={saving}>保存实盘数量</Button>
            <Button type="primary" icon={<CheckOutlined />} onClick={() => doAction(detail, 'complete', '完成')}>完成盘点</Button>
          </Space>
        ) : null}
      >
        {detail && (
          <>
            <Descriptions column={3} size="small" bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态"><DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></Descriptions.Item>
              <Descriptions.Item label="盘点日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="仓库">{detail.warehouse_name}</Descriptions.Item>
              <Descriptions.Item label="冻结时间">{detail.frozen_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="完成时间">{detail.completed_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="摘要">{detail.description || '-'}</Descriptions.Item>
            </Descriptions>
            <Table columns={lineColumns} dataSource={detail.lines || []} rowKey="id" size="small" pagination={false} />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default InventoryManagement;
