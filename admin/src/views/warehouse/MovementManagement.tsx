import React, { useEffect, useState } from 'react';
import {
  Table, Button, Modal, Form, Input, InputNumber, message, Select, Space,
  DatePicker, Drawer, Descriptions, Tag,
} from 'antd';
import { PlusOutlined, ReloadOutlined, CheckOutlined, StopOutlined, UndoOutlined, EyeOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { warehouseApi } from '../../services/api';
import { SkuSelect, DocStatusTag, useWarehouses } from './common';

const { Option } = Select;

const MovementManagement: React.FC = () => {
  const warehouses = useWarehouses();
  const [data, setData] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});

  const [modalVisible, setModalVisible] = useState(false);
  const [form] = Form.useForm();
  const [fromLocators, setFromLocators] = useState<any[]>([]);
  const [toLocators, setToLocators] = useState<any[]>([]);
  const [rowLots, setRowLots] = useState<Record<string, any[]>>({});

  const [detail, setDetail] = useState<any>(null);
  const [detailVisible, setDetailVisible] = useState(false);

  const fromWarehouseId = Form.useWatch('from_warehouse_id', form);
  const toWarehouseId = Form.useWatch('to_warehouse_id', form);

  const fetchData = async (p = page) => {
    setLoading(true);
    try {
      const res = await warehouseApi.movementDocs({ page: p, page_size: 20, ...filters });
      setData(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载调拨单失败');
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(1); }, [filters]);
  useEffect(() => {
    if (!fromWarehouseId) { setFromLocators([]); return; }
    warehouseApi.locators({ warehouse_id: fromWarehouseId })
      .then((res) => setFromLocators(res.data?.results || [])).catch(() => setFromLocators([]));
  }, [fromWarehouseId]);
  useEffect(() => {
    if (!toWarehouseId) { setToLocators([]); return; }
    warehouseApi.locators({ warehouse_id: toWarehouseId })
      .then((res) => setToLocators(res.data?.results || [])).catch(() => setToLocators([]));
  }, [toWarehouseId]);

  const loadLots = async (name: number, skuId?: number) => {
    if (!skuId) { setRowLots((prev) => ({ ...prev, [String(name)]: [] })); return; }
    try {
      const res = await warehouseApi.lots({ sku_id: skuId });
      setRowLots((prev) => ({ ...prev, [String(name)]: res.data?.results || [] }));
    } catch { /* 忽略 */ }
  };

  const openCreate = () => {
    setRowLots({});
    form.resetFields();
    form.setFieldsValue({ doc_date: dayjs(), lines: [{ quantity: 1 }] });
    setModalVisible(true);
  };

  const handleSubmit = async () => {
    const values = await form.validateFields();
    if (values.from_warehouse_id === values.to_warehouse_id) {
      message.warning('调出与调入仓库相同（仅库位间转移），请确认库位');
    }
    const payload = {
      from_warehouse_id: values.from_warehouse_id,
      to_warehouse_id: values.to_warehouse_id,
      doc_date: values.doc_date ? values.doc_date.format('YYYY-MM-DD') : undefined,
      description: values.description || '',
      lines: (values.lines || []).map((line: any) => ({
        sku_id: line.sku_id,
        quantity: line.quantity,
        from_locator_id: line.from_locator_id || null,
        to_locator_id: line.to_locator_id || null,
        lot_id: line.lot_id || null,
        unit_cost: line.unit_cost ?? null,
      })),
    };
    try {
      await warehouseApi.createMovementDoc(payload);
      message.success('调拨单已创建');
      setModalVisible(false);
      fetchData(1);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doAction = (record: any, action: string, label: string) => {
    Modal.confirm({
      title: `确认${label}调拨单 ${record.doc_no}？`,
      onOk: async () => {
        try {
          if (action === 'complete') await warehouseApi.completeMovementDoc(record.id);
          else await warehouseApi.movementDocAction(record.id, action);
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
    { title: '调拨单号', dataIndex: 'doc_no', key: 'doc_no' },
    { title: '业务日期', dataIndex: 'doc_date', key: 'doc_date' },
    { title: '调出仓库', dataIndex: 'from_warehouse_name', key: 'from_warehouse_name' },
    { title: '调入仓库', dataIndex: 'to_warehouse_name', key: 'to_warehouse_name' },
    { title: '摘要', dataIndex: 'description', key: 'description', ellipsis: true },
    {
      title: '状态', dataIndex: 'doc_status', key: 'doc_status',
      render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
    },
    { title: '过账', dataIndex: 'posted', key: 'posted', render: (v: string) => (v && v !== 'N' ? <Tag color="green">已过账</Tag> : '-') },
    {
      title: '操作', key: 'action', width: 280,
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" icon={<EyeOutlined />} onClick={async () => {
            const res = await warehouseApi.movementDocDetail(record.id);
            setDetail(res.data);
            setDetailVisible(true);
          }}>详情</Button>
          {record.doc_status === 'DR' && (
            <Button type="link" size="small" icon={<CheckOutlined />} onClick={() => doAction(record, 'complete', '完成')}>完成</Button>
          )}
          {record.doc_status === 'CO' && (
            <>
              <Button type="link" size="small" danger icon={<StopOutlined />} onClick={() => doAction(record, 'void', '作废')}>作废</Button>
              <Button type="link" size="small" icon={<UndoOutlined />} onClick={() => doAction(record, 'reverse', '冲销')}>冲销</Button>
            </>
          )}
        </Space>
      ),
    },
  ];

  const lineColumns = [
    { title: 'SKU', dataIndex: 'sku_code', key: 'sku_code' },
    { title: '商品', dataIndex: 'product_name', key: 'product_name' },
    { title: '调出库位', dataIndex: 'from_locator_code', key: 'from_locator_code', render: (v: string) => v || '-' },
    { title: '调入库位', dataIndex: 'to_locator_code', key: 'to_locator_code', render: (v: string) => v || '-' },
    { title: '批次', dataIndex: 'lot_code', key: 'lot_code', render: (v: string) => v || '-' },
    { title: '数量', dataIndex: 'quantity', key: 'quantity' },
    { title: '已确认', dataIndex: 'confirmed_quantity', key: 'confirmed_quantity' },
    { title: '单位成本', dataIndex: 'unit_cost', key: 'unit_cost', render: (v: any) => (v != null ? Number(v).toFixed(2) : '-') },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <h2>库存调拨</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => fetchData()}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增调拨单</Button>
        </Space>
      </div>

      <Space style={{ marginBottom: 12 }} wrap>
        <Select allowClear placeholder="仓库（调出或调入）" style={{ width: 210 }} onChange={(v) => setFilters((f) => ({ ...f, warehouse_id: v }))}>
          {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
        </Select>
        <Select allowClear placeholder="状态" style={{ width: 130 }} onChange={(v) => setFilters((f) => ({ ...f, doc_status: v }))}>
          <Option value="DR">草稿</Option>
          <Option value="CO">已完成</Option>
          <Option value="VO">已作废</Option>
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
        title="新增调拨单"
        open={modalVisible}
        onOk={handleSubmit}
        onCancel={() => setModalVisible(false)}
        width={1080}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Space size="large" wrap>
            <Form.Item name="from_warehouse_id" label="调出仓库" rules={[{ required: true, message: '请选择调出仓库' }]}>
              <Select style={{ width: 200 }}>
                {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="to_warehouse_id" label="调入仓库" rules={[{ required: true, message: '请选择调入仓库' }]}>
              <Select style={{ width: 200 }}>
                {warehouses.map((w: any) => <Option key={w.id} value={w.id}>{w.name}</Option>)}
              </Select>
            </Form.Item>
            <Form.Item name="doc_date" label="业务日期" rules={[{ required: true }]}>
              <DatePicker />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="摘要">
            <Input />
          </Form.Item>
          <div style={{ color: '#888', marginBottom: 8 }}>
            调拨完成时先按调出仓当前成本出库，再按同一成本调入目标仓；同仓不同库位可用于库位转移。
          </div>
          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...rest }) => (
                  <Space key={key} style={{ display: 'flex', marginBottom: 8 }} align="baseline" wrap>
                    <Form.Item {...rest} name={[name, 'sku_id']} rules={[{ required: true, message: '请选择 SKU' }]} style={{ width: 290 }}>
                      <SkuSelect onChange={(v) => loadLots(name, v)} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'quantity']} rules={[{ required: true, message: '数量' }]}>
                      <InputNumber min={1} precision={0} placeholder="数量" style={{ width: 100 }} />
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'from_locator_id']} style={{ width: 140 }}>
                      <Select allowClear placeholder="调出库位">
                        {fromLocators.map((l: any) => <Option key={l.id} value={l.id}>{l.code}</Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'to_locator_id']} style={{ width: 140 }}>
                      <Select allowClear placeholder="调入库位">
                        {toLocators.map((l: any) => <Option key={l.id} value={l.id}>{l.code}</Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'lot_id']} style={{ width: 140 }}>
                      <Select allowClear placeholder="批次" showSearch optionFilterProp="children">
                        {(rowLots[String(name)] || []).map((l: any) => <Option key={l.id} value={l.id}>{l.code}</Option>)}
                      </Select>
                    </Form.Item>
                    <Form.Item {...rest} name={[name, 'unit_cost']}>
                      <InputNumber min={0} precision={4} placeholder="成本(可空)" style={{ width: 120 }} />
                    </Form.Item>
                    {fields.length > 1 && <Button type="link" danger onClick={() => remove(name)}>删除</Button>}
                  </Space>
                ))}
                <Button type="dashed" onClick={() => add({ quantity: 1 })} icon={<PlusOutlined />} style={{ width: 200 }}>
                  添加明细
                </Button>
              </>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `调拨单 ${detail.doc_no}` : '调拨单详情'}
        open={detailVisible}
        onClose={() => setDetailVisible(false)}
        width={1000}
      >
        {detail && (
          <>
            <Descriptions column={3} size="small" bordered style={{ marginBottom: 16 }}>
              <Descriptions.Item label="状态"><DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></Descriptions.Item>
              <Descriptions.Item label="业务日期">{detail.doc_date}</Descriptions.Item>
              <Descriptions.Item label="过账">{detail.posted_display || '-'}</Descriptions.Item>
              <Descriptions.Item label="调出仓库">{detail.from_warehouse_name}</Descriptions.Item>
              <Descriptions.Item label="调入仓库">{detail.to_warehouse_name}</Descriptions.Item>
              <Descriptions.Item label="完成时间">{detail.completed_at || '-'}</Descriptions.Item>
              <Descriptions.Item label="摘要" span={3}>{detail.description || '-'}</Descriptions.Item>
            </Descriptions>
            <Table columns={lineColumns} dataSource={detail.lines || []} rowKey="id" size="small" pagination={false} />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default MovementManagement;
