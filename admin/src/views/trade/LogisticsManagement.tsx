// M6-2 物流管理：派车单、车辆档案、司机档案
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table,
  Tabs, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, DeleteOutlined, EditOutlined, PlusOutlined,
  ReloadOutlined, SendOutlined, StopOutlined,
} from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const TRANSPORT_STATUS: Record<string, { label: string; color: string }> = {
  dispatched: { label: '已派车', color: 'processing' },
  loaded: { label: '已装货', color: 'blue' },
  in_transit: { label: '在途', color: 'orange' },
  delivered: { label: '已送达', color: 'green' },
  settled: { label: '已结算', color: 'cyan' },
  cancelled: { label: '已取消', color: 'red' },
};

const ARCHIVE_STATUS: Record<string, { label: string; color: string }> = {
  active: { label: '启用', color: 'green' },
  inactive: { label: '停用', color: 'default' },
};

const tag = (map: Record<string, { label: string; color: string }>, status: string, display?: string) => (
  <Tag color={map[status]?.color || 'default'}>{display || map[status]?.label || status || '-'}</Tag>
);

const LogisticsManagement: React.FC = () => {
  const [meta, setMeta] = useState<any>({});

  const [orders, setOrders] = useState<any[]>([]);
  const [orderCount, setOrderCount] = useState(0);
  const [orderPage, setOrderPage] = useState(1);
  const [orderLoading, setOrderLoading] = useState(false);
  const [orderFilter, setOrderFilter] = useState<Record<string, any>>({});
  const [orderKeyword, setOrderKeyword] = useState('');

  const [vehicles, setVehicles] = useState<any[]>([]);
  const [vehicleCount, setVehicleCount] = useState(0);
  const [vehiclePage, setVehiclePage] = useState(1);
  const [vehicleLoading, setVehicleLoading] = useState(false);
  const [vehicleKeyword, setVehicleKeyword] = useState('');

  const [drivers, setDrivers] = useState<any[]>([]);
  const [driverCount, setDriverCount] = useState(0);
  const [driverPage, setDriverPage] = useState(1);
  const [driverLoading, setDriverLoading] = useState(false);
  const [driverKeyword, setDriverKeyword] = useState('');

  const [dispatchOpen, setDispatchOpen] = useState(false);
  const [dispatchForm] = Form.useForm();
  const [deliveryOptions, setDeliveryOptions] = useState<any[]>([]);
  const [dispatchCarrier, setDispatchCarrier] = useState<number | undefined>();

  const [vehicleOpen, setVehicleOpen] = useState(false);
  const [editingVehicle, setEditingVehicle] = useState<any>(null);
  const [vehicleForm] = Form.useForm();

  const [driverOpen, setDriverOpen] = useState(false);
  const [editingDriver, setEditingDriver] = useState<any>(null);
  const [driverForm] = Form.useForm();

  const carrierOptions = useMemo(
    () => (meta.carriers || []).map((c: any) => ({
      label: `${c.code || ''} ${c.name}`, value: c.id,
    })),
    [meta],
  );
  const vehicleOptions = useMemo(
    () => (meta.vehicles || []).filter(
      (v: any) => !dispatchCarrier || v.carrier_id === dispatchCarrier,
    ),
    [meta, dispatchCarrier],
  );
  const driverOptions = useMemo(
    () => (meta.drivers || []).filter(
      (d: any) => !dispatchCarrier || d.carrier_id === dispatchCarrier,
    ),
    [meta, dispatchCarrier],
  );

  const loadMeta = async () => {
    try {
      const res = await tradeApi.meta();
      setMeta(res.data || {});
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const loadOrders = async (p = 1, f = orderFilter, q = orderKeyword) => {
    setOrderLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.transportOrders(params);
      setOrders(res.data?.results || []);
      setOrderCount(res.data?.count || 0);
      setOrderPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载派车单失败');
    } finally {
      setOrderLoading(false);
    }
  };

  const loadVehicles = async (p = 1, q = vehicleKeyword) => {
    setVehicleLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.vehicles(params);
      setVehicles(res.data?.results || []);
      setVehicleCount(res.data?.count || 0);
      setVehiclePage(p);
    } catch (e: any) {
      message.error(e?.message || '加载车辆失败');
    } finally {
      setVehicleLoading(false);
    }
  };

  const loadDrivers = async (p = 1, q = driverKeyword) => {
    setDriverLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.drivers(params);
      setDrivers(res.data?.results || []);
      setDriverCount(res.data?.count || 0);
      setDriverPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载司机失败');
    } finally {
      setDriverLoading(false);
    }
  };

  useEffect(() => {
    loadMeta();
    loadOrders(1);
    loadVehicles(1);
    loadDrivers(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openDispatch = async () => {
    dispatchForm.resetFields();
    dispatchForm.setFieldsValue({ freight_rate: 0 });
    setDispatchCarrier(undefined);
    setDispatchOpen(true);
    try {
      const res = await tradeApi.deliveryOrders({
        page_size: 100,
        status: 'planned,dispatched,weighing_in,loading',
      });
      setDeliveryOptions(res.data?.results || []);
    } catch {
      setDeliveryOptions([]);
    }
  };

  const submitDispatch = async () => {
    const values = await dispatchForm.validateFields();
    try {
      await tradeApi.createTransportOrder({
        delivery_order_id: values.delivery_order_id,
        carrier_id: values.carrier_id,
        vehicle_id: values.vehicle_id,
        driver_id: values.driver_id,
        freight_rate: values.freight_rate ?? 0,
        freight_bearer: values.freight_bearer || undefined,
        note: values.note || '',
      });
      message.success('派车单已创建');
      setDispatchOpen(false);
      loadOrders(1);
    } catch (e: any) {
      message.error(e?.message || '派车失败');
    }
  };

  const transportAction = async (record: any, action: string, label: string) => {
    try {
      await tradeApi.transportOrderAction(record.id, action);
      message.success(`${label}成功`);
      loadOrders(orderPage);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openVehicleCreate = () => {
    setEditingVehicle(null);
    vehicleForm.resetFields();
    vehicleForm.setFieldsValue({ max_load: 0, status: 'active' });
    setVehicleOpen(true);
  };

  const openVehicleEdit = (record: any) => {
    setEditingVehicle(record);
    vehicleForm.resetFields();
    vehicleForm.setFieldsValue({
      carrier_id: record.carrier,
      plate_no: record.plate_no,
      vehicle_type: record.vehicle_type,
      max_load: Number(record.max_load || 0),
      status: record.status,
    });
    setVehicleOpen(true);
  };

  const submitVehicle = async () => {
    const values = await vehicleForm.validateFields();
    const payload = {
      carrier_id: values.carrier_id,
      plate_no: values.plate_no,
      vehicle_type: values.vehicle_type || '',
      max_load: values.max_load ?? 0,
      status: values.status || 'active',
    };
    try {
      if (editingVehicle) {
        await tradeApi.updateVehicle(editingVehicle.id, payload);
        message.success('车辆已更新');
      } else {
        await tradeApi.createVehicle(payload);
        message.success('车辆已创建');
      }
      setVehicleOpen(false);
      loadVehicles(editingVehicle ? vehiclePage : 1);
      loadMeta();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeVehicle = async (record: any) => {
    try {
      await tradeApi.deleteVehicle(record.id);
      message.success('车辆已删除');
      loadVehicles(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDriverCreate = () => {
    setEditingDriver(null);
    driverForm.resetFields();
    driverForm.setFieldsValue({ status: 'active' });
    setDriverOpen(true);
  };

  const openDriverEdit = (record: any) => {
    setEditingDriver(record);
    driverForm.resetFields();
    driverForm.setFieldsValue({
      carrier_id: record.carrier,
      name: record.name,
      phone: record.phone,
      id_no_masked: record.id_no_masked,
      license_no: record.license_no,
      status: record.status,
    });
    setDriverOpen(true);
  };

  const submitDriver = async () => {
    const values = await driverForm.validateFields();
    const payload = {
      carrier_id: values.carrier_id,
      name: values.name,
      phone: values.phone || '',
      id_no_masked: values.id_no_masked || '',
      license_no: values.license_no || '',
      status: values.status || 'active',
    };
    try {
      if (editingDriver) {
        await tradeApi.updateDriver(editingDriver.id, payload);
        message.success('司机已更新');
      } else {
        await tradeApi.createDriver(payload);
        message.success('司机已创建');
      }
      setDriverOpen(false);
      loadDrivers(editingDriver ? driverPage : 1);
      loadMeta();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeDriver = async (record: any) => {
    try {
      await tradeApi.deleteDriver(record.id);
      message.success('司机已删除');
      loadDrivers(1);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const transportTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="派车单号/提货单/车牌/司机"
          style={{ width: 260 }}
          value={orderKeyword}
          onChange={(e) => setOrderKeyword(e.target.value)}
          onSearch={() => loadOrders(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 140 }}
          options={Object.entries(TRANSPORT_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...orderFilter, status: value };
            setOrderFilter(next);
            loadOrders(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadOrders(orderPage)}>刷新</Button>
        <Permission required="trade:logistics:dispatch">
          <Button type="primary" icon={<PlusOutlined />} onClick={openDispatch}>新建派车单</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={orderLoading}
        dataSource={orders}
        scroll={{ x: 1250 }}
        columns={[
          { title: '派车单号', dataIndex: 'doc_no', width: 150 },
          { title: '提货单', dataIndex: 'delivery_doc_no', width: 150 },
          { title: '承运商', dataIndex: 'carrier_name', ellipsis: true },
          { title: '车牌', dataIndex: 'plate_no', width: 110 },
          { title: '司机', dataIndex: 'driver_name', width: 100 },
          { title: '运费承担', dataIndex: 'freight_bearer_display', width: 110 },
          {
            title: '运费', dataIndex: 'freight_amount', width: 120, align: 'right' as const,
            render: money,
          },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: string, row: any) => tag(TRANSPORT_STATUS, v, row.status_display),
          },
          { title: '派车时间', dataIndex: 'dispatched_at', width: 170 },
          {
            title: '操作', width: 240, fixed: 'right' as const,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:logistics:dispatch">
                  {row.status === 'dispatched' && (
                    <Button size="small" onClick={() => transportAction(row, 'load', '装货')}>装货</Button>
                  )}
                  {row.status === 'loaded' && (
                    <Button size="small" icon={<SendOutlined />} onClick={() => transportAction(row, 'depart', '发车')}>发车</Button>
                  )}
                  {row.status === 'in_transit' && (
                    <Button size="small" icon={<CheckCircleOutlined />} onClick={() => transportAction(row, 'deliver', '送达')}>送达</Button>
                  )}
                  {row.status === 'delivered' && (
                    <Button size="small" onClick={() => transportAction(row, 'settle', '结算')}>结算</Button>
                  )}
                  {!['delivered', 'settled', 'cancelled'].includes(row.status) && (
                    <Popconfirm title="取消该派车单？" onConfirm={() => transportAction(row, 'cancel', '取消')}>
                      <Button size="small" danger icon={<StopOutlined />} />
                    </Popconfirm>
                  )}
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: orderPage, total: orderCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadOrders(p),
        }}
      />
    </>
  );

  const vehiclesTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="车牌/车型/承运商"
          style={{ width: 240 }}
          value={vehicleKeyword}
          onChange={(e) => setVehicleKeyword(e.target.value)}
          onSearch={() => loadVehicles(1)}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadVehicles(vehiclePage)}>刷新</Button>
        <Permission required="trade:logistics:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openVehicleCreate}>新建车辆</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={vehicleLoading}
        dataSource={vehicles}
        columns={[
          { title: '车牌号', dataIndex: 'plate_no', width: 130 },
          { title: '承运商', dataIndex: 'carrier_name', ellipsis: true },
          { title: '车型', dataIndex: 'vehicle_type', width: 140 },
          { title: '核定载重', dataIndex: 'max_load', width: 120, align: 'right' as const, render: money },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: string, row: any) => tag(ARCHIVE_STATUS, v, row.status_display),
          },
          {
            title: '操作', width: 160,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:logistics:manage">
                  <Button size="small" icon={<EditOutlined />} onClick={() => openVehicleEdit(row)}>编辑</Button>
                  <Popconfirm title="删除该车辆？" onConfirm={() => removeVehicle(row)}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: vehiclePage, total: vehicleCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadVehicles(p),
        }}
      />
    </>
  );

  const driversTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="姓名/电话/驾照/承运商"
          style={{ width: 240 }}
          value={driverKeyword}
          onChange={(e) => setDriverKeyword(e.target.value)}
          onSearch={() => loadDrivers(1)}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadDrivers(driverPage)}>刷新</Button>
        <Permission required="trade:logistics:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openDriverCreate}>新建司机</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={driverLoading}
        dataSource={drivers}
        columns={[
          { title: '姓名', dataIndex: 'name', width: 120 },
          { title: '承运商', dataIndex: 'carrier_name', ellipsis: true },
          { title: '电话', dataIndex: 'phone', width: 140 },
          { title: '证件号', dataIndex: 'id_no_masked', width: 170 },
          { title: '驾驶证号', dataIndex: 'license_no', width: 170 },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: string, row: any) => tag(ARCHIVE_STATUS, v, row.status_display),
          },
          {
            title: '操作', width: 160,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:logistics:manage">
                  <Button size="small" icon={<EditOutlined />} onClick={() => openDriverEdit(row)}>编辑</Button>
                  <Popconfirm title="删除该司机？" onConfirm={() => removeDriver(row)}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: driverPage, total: driverCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadDrivers(p),
        }}
      />
    </>
  );

  return (
    <div>
      <Tabs
        defaultActiveKey="transport"
        items={[
          { key: 'transport', label: '派车单', children: transportTab },
          { key: 'vehicles', label: '车辆', children: vehiclesTab },
          { key: 'drivers', label: '司机', children: driversTab },
        ]}
      />

      <Modal
        title="新建派车单"
        open={dispatchOpen}
        onCancel={() => setDispatchOpen(false)}
        onOk={submitDispatch}
        okText="创建"
        destroyOnClose
      >
        <Form form={dispatchForm} layout="vertical">
          <Form.Item name="delivery_order_id" label="提货单" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={deliveryOptions.map((o: any) => ({
                value: o.id,
                label: `${o.doc_no} ${o.partner_name || ''} ${o.sku_code || ''}`,
              }))}
              placeholder="选择待派车的提货单"
            />
          </Form.Item>
          <Form.Item name="carrier_id" label="承运商" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={carrierOptions}
              onChange={(value) => {
                setDispatchCarrier(value);
                dispatchForm.setFieldsValue({ vehicle_id: undefined, driver_id: undefined });
              }}
            />
          </Form.Item>
          <Form.Item name="vehicle_id" label="车辆" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={vehicleOptions.map((v: any) => ({
                value: v.id, label: `${v.plate_no} ${v.vehicle_type || ''}`,
              }))}
              placeholder={dispatchCarrier ? '选择车辆' : '请先选择承运商'}
            />
          </Form.Item>
          <Form.Item name="driver_id" label="司机" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={driverOptions.map((d: any) => ({
                value: d.id, label: `${d.name} ${d.phone || ''}`,
              }))}
              placeholder={dispatchCarrier ? '选择司机' : '请先选择承运商'}
            />
          </Form.Item>
          <Space>
            <Form.Item name="freight_rate" label="运费单价">
              <InputNumber min={0} precision={6} style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="freight_bearer" label="运费承担">
              <Select
                allowClear
                style={{ width: 180 }}
                options={(meta.freight_bearers || []).map((t: any) => ({
                  value: t.value, label: t.label,
                }))}
              />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingVehicle ? `编辑车辆 ${editingVehicle.plate_no}` : '新建车辆'}
        open={vehicleOpen}
        onCancel={() => setVehicleOpen(false)}
        onOk={submitVehicle}
        okText="保存"
        destroyOnClose
      >
        <Form form={vehicleForm} layout="vertical">
          <Form.Item name="carrier_id" label="承运商" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={carrierOptions} />
          </Form.Item>
          <Form.Item name="plate_no" label="车牌号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Space>
            <Form.Item name="vehicle_type" label="车型">
              <Input style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="max_load" label="核定载重">
              <InputNumber min={0} precision={4} style={{ width: 150 }} />
            </Form.Item>
            <Form.Item name="status" label="状态">
              <Select
                style={{ width: 110 }}
                options={[{ value: 'active', label: '启用' }, { value: 'inactive', label: '停用' }]}
              />
            </Form.Item>
          </Space>
        </Form>
      </Modal>

      <Modal
        title={editingDriver ? `编辑司机 ${editingDriver.name}` : '新建司机'}
        open={driverOpen}
        onCancel={() => setDriverOpen(false)}
        onOk={submitDriver}
        okText="保存"
        destroyOnClose
      >
        <Form form={driverForm} layout="vertical">
          <Form.Item name="carrier_id" label="承运商" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={carrierOptions} />
          </Form.Item>
          <Form.Item name="name" label="姓名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Space wrap>
            <Form.Item name="phone" label="电话">
              <Input style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="license_no" label="驾驶证号">
              <Input style={{ width: 200 }} />
            </Form.Item>
          </Space>
          <Form.Item name="id_no_masked" label="证件号（脱敏）">
            <Input placeholder="如 1301********1234" />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select
              style={{ width: 140 }}
              options={[{ value: 'active', label: '启用' }, { value: 'inactive', label: '停用' }]}
            />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default LogisticsManagement;