// M6-2 过磅管理：磅单台账与地磅设备
import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch,
  Table, Tabs, Tag, message,
} from 'antd';
import {
  CheckCircleOutlined, DeleteOutlined, EditOutlined, PlusOutlined,
  ReloadOutlined, StopOutlined,
} from '@ant-design/icons';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { tradeApi } from '../../services/tradeApi';

const TICKET_STATUS: Record<string, { label: string; color: string }> = {
  pending: { label: '待称重', color: 'default' },
  weighed_in: { label: '已进场地磅', color: 'orange' },
  weighed_out: { label: '已出场过磅', color: 'blue' },
  confirmed: { label: '已确认', color: 'green' },
  voided: { label: '已作废', color: 'red' },
};

const PROTOCOLS = [
  { value: 'serial', label: '串口' },
  { value: 'tcp', label: 'TCP' },
  { value: 'http', label: 'HTTP 中间件' },
  { value: 'sdk', label: '厂商 SDK' },
];

const tag = (map: Record<string, { label: string; color: string }>, status: string, display?: string) => (
  <Tag color={map[status]?.color || 'default'}>{display || map[status]?.label || status || '-'}</Tag>
);

const WeighManagement: React.FC = () => {
  const [meta, setMeta] = useState<any>({});

  const [tickets, setTickets] = useState<any[]>([]);
  const [ticketCount, setTicketCount] = useState(0);
  const [ticketPage, setTicketPage] = useState(1);
  const [ticketLoading, setTicketLoading] = useState(false);
  const [ticketFilter, setTicketFilter] = useState<Record<string, any>>({});
  const [ticketKeyword, setTicketKeyword] = useState('');

  const [devices, setDevices] = useState<any[]>([]);
  const [deviceCount, setDeviceCount] = useState(0);
  const [devicePage, setDevicePage] = useState(1);
  const [deviceLoading, setDeviceLoading] = useState(false);
  const [deviceKeyword, setDeviceKeyword] = useState('');

  const [ticketOpen, setTicketOpen] = useState(false);
  const [ticketForm] = Form.useForm();
  const [deliveryOptions, setDeliveryOptions] = useState<any[]>([]);

  const [deviceOpen, setDeviceOpen] = useState(false);
  const [editingDevice, setEditingDevice] = useState<any>(null);
  const [deviceForm] = Form.useForm();

  const deviceOptions = useMemo(
    () => (meta.weigh_devices || []).map((d: any) => ({
      label: `${d.code} ${d.name}`, value: d.id,
    })),
    [meta],
  );
  const warehouseOptions = useMemo(
    () => (meta.warehouses || []).map((w: any) => ({
      label: `${w.code || ''} ${w.name}`, value: w.id,
    })),
    [meta],
  );

  const loadMeta = async () => {
    try {
      const res = await tradeApi.meta();
      setMeta(res.data || {});
    } catch (e: any) {
      message.error(e?.message || '加载基础资料失败');
    }
  };

  const loadTickets = async (p = 1, f = ticketFilter, q = ticketKeyword) => {
    setTicketLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.weighTickets(params);
      setTickets(res.data?.results || []);
      setTicketCount(res.data?.count || 0);
      setTicketPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载磅单失败');
    } finally {
      setTicketLoading(false);
    }
  };

  const loadDevices = async (p = 1, q = deviceKeyword) => {
    setDeviceLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      const res = await tradeApi.weighDevices(params);
      setDevices(res.data?.results || []);
      setDeviceCount(res.data?.count || 0);
      setDevicePage(p);
    } catch (e: any) {
      message.error(e?.message || '加载地磅设备失败');
    } finally {
      setDeviceLoading(false);
    }
  };

  useEffect(() => {
    loadMeta();
    loadTickets(1);
    loadDevices(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const openTicketCreate = async () => {
    ticketForm.resetFields();
    setTicketOpen(true);
    try {
      const res = await tradeApi.deliveryOrders({
        page_size: 100,
        status: 'planned,dispatched,weighing_in,loading,weighing_out',
      });
      setDeliveryOptions(res.data?.results || []);
    } catch {
      setDeliveryOptions([]);
    }
  };

  const submitTicket = async () => {
    const values = await ticketForm.validateFields();
    try {
      await tradeApi.createWeighTicket({
        delivery_order_id: values.delivery_order_id,
        gross_weight: values.gross_weight ?? null,
        tare_weight: values.tare_weight ?? null,
        plate_no: values.plate_no || '',
        ticket_no: values.ticket_no || '',
        device_id: values.device_id ?? null,
        note: values.note || '',
      });
      message.success('磅单已录入');
      setTicketOpen(false);
      loadTickets(1);
    } catch (e: any) {
      message.error(e?.message || '录入失败');
    }
  };

  const ticketAction = async (record: any, action: string, label: string) => {
    try {
      await tradeApi.weighTicketAction(record.id, action);
      message.success(`${label}成功`);
      loadTickets(ticketPage);
    } catch (e: any) {
      message.error(e?.message || `${label}失败`);
    }
  };

  const openDeviceCreate = () => {
    setEditingDevice(null);
    deviceForm.resetFields();
    deviceForm.setFieldsValue({ protocol: 'http', adapter_code: 'default', is_active: true });
    setDeviceOpen(true);
  };

  const openDeviceEdit = (record: any) => {
    setEditingDevice(record);
    deviceForm.resetFields();
    deviceForm.setFieldsValue({
      code: record.code,
      name: record.name,
      protocol: record.protocol,
      endpoint: record.endpoint,
      adapter_code: record.adapter_code,
      warehouse_id: record.warehouse || undefined,
      is_active: record.is_active,
    });
    setDeviceOpen(true);
  };

  const submitDevice = async () => {
    const values = await deviceForm.validateFields();
    const payload = {
      code: values.code,
      name: values.name,
      protocol: values.protocol || 'http',
      endpoint: values.endpoint || '',
      adapter_code: values.adapter_code || 'default',
      warehouse_id: values.warehouse_id ?? null,
      is_active: !!values.is_active,
    };
    try {
      if (editingDevice) {
        await tradeApi.updateWeighDevice(editingDevice.id, payload);
        message.success('地磅设备已更新');
      } else {
        await tradeApi.createWeighDevice(payload);
        message.success('地磅设备已创建');
      }
      setDeviceOpen(false);
      loadDevices(editingDevice ? devicePage : 1);
      loadMeta();
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const removeDevice = async (record: any) => {
    try {
      await tradeApi.deleteWeighDevice(record.id);
      message.success('地磅设备已删除');
      loadDevices(1);
      loadMeta();
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const ticketsTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="磅单号/车牌/提货单"
          style={{ width: 240 }}
          value={ticketKeyword}
          onChange={(e) => setTicketKeyword(e.target.value)}
          onSearch={() => loadTickets(1)}
        />
        <Select
          allowClear placeholder="状态" style={{ width: 140 }}
          options={Object.entries(TICKET_STATUS).map(([value, v]) => ({ value, label: v.label }))}
          onChange={(value) => {
            const next = { ...ticketFilter, status: value };
            setTicketFilter(next);
            loadTickets(1, next);
          }}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadTickets(ticketPage)}>刷新</Button>
        <Permission required="trade:weigh:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openTicketCreate}>录入磅单</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={ticketLoading}
        dataSource={tickets}
        scroll={{ x: 1350 }}
        columns={[
          { title: '磅单号', dataIndex: 'ticket_no', width: 150 },
          { title: '提货单', dataIndex: 'delivery_doc_no', width: 150 },
          { title: '车牌', dataIndex: 'plate_no', width: 110 },
          { title: '地磅设备', dataIndex: 'device_code', width: 110 },
          { title: '毛重', dataIndex: 'gross_weight', width: 110, align: 'right' as const, render: money },
          { title: '皮重', dataIndex: 'tare_weight', width: 110, align: 'right' as const, render: money },
          { title: '净重', dataIndex: 'net_weight', width: 110, align: 'right' as const, render: money },
          { title: '进场时间', dataIndex: 'weigh_in_at', width: 170 },
          { title: '出场时间', dataIndex: 'weigh_out_at', width: 170 },
          { title: '来源', dataIndex: 'source_display', width: 100 },
          {
            title: '状态', dataIndex: 'status', width: 110,
            render: (v: string, row: any) => tag(TICKET_STATUS, v, row.status_display),
          },
          {
            title: '操作', width: 180, fixed: 'right' as const,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:weigh:manage">
                  {row.status === 'weighed_out' && (
                    <Button
                      size="small" type="primary" icon={<CheckCircleOutlined />}
                      onClick={() => ticketAction(row, 'confirm', '确认')}
                    >
                      确认
                    </Button>
                  )}
                  {!['confirmed', 'voided'].includes(row.status) && (
                    <Popconfirm title="作废该磅单？" onConfirm={() => ticketAction(row, 'void', '作废')}>
                      <Button size="small" danger icon={<StopOutlined />}>作废</Button>
                    </Popconfirm>
                  )}
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: ticketPage, total: ticketCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadTickets(p),
        }}
      />
    </>
  );

  const devicesTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Input.Search
          allowClear
          placeholder="设备编码/名称"
          style={{ width: 240 }}
          value={deviceKeyword}
          onChange={(e) => setDeviceKeyword(e.target.value)}
          onSearch={() => loadDevices(1)}
        />
        <Button icon={<ReloadOutlined />} onClick={() => loadDevices(devicePage)}>刷新</Button>
        <Permission required="trade:weigh:device">
          <Button type="primary" icon={<PlusOutlined />} onClick={openDeviceCreate}>新建地磅设备</Button>
        </Permission>
      </Space>
      <Table
        rowKey="id"
        loading={deviceLoading}
        dataSource={devices}
        columns={[
          { title: '设备编码', dataIndex: 'code', width: 130 },
          { title: '设备名称', dataIndex: 'name', ellipsis: true },
          { title: '协议', dataIndex: 'protocol_display', width: 130 },
          { title: '接入地址', dataIndex: 'endpoint', width: 220, ellipsis: true },
          { title: '适配器', dataIndex: 'adapter_code', width: 120 },
          { title: '仓库', dataIndex: 'warehouse_name', width: 140 },
          {
            title: '启用', dataIndex: 'is_active', width: 80,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
          },
          {
            title: '操作', width: 160,
            render: (_: any, row: any) => (
              <Space size={4}>
                <Permission required="trade:weigh:device">
                  <Button size="small" icon={<EditOutlined />} onClick={() => openDeviceEdit(row)}>编辑</Button>
                  <Popconfirm title="删除该地磅设备？" onConfirm={() => removeDevice(row)}>
                    <Button size="small" danger icon={<DeleteOutlined />} />
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        pagination={{
          current: devicePage, total: deviceCount, pageSize: 20, showTotal: (t) => `共 ${t} 条`,
          onChange: (p) => loadDevices(p),
        }}
      />
    </>
  );

  return (
    <div>
      <Tabs
        defaultActiveKey="tickets"
        items={[
          { key: 'tickets', label: '磅单', children: ticketsTab },
          { key: 'devices', label: '地磅设备', children: devicesTab },
        ]}
      />

      <Modal
        title="录入磅单"
        open={ticketOpen}
        width={660}
        onCancel={() => setTicketOpen(false)}
        onOk={submitTicket}
        okText="保存"
        destroyOnClose
      >
        <Form form={ticketForm} layout="vertical">
          <Form.Item name="delivery_order_id" label="提货单" rules={[{ required: true }]}>
            <Select
              showSearch optionFilterProp="label"
              options={deliveryOptions.map((o: any) => ({
                value: o.id,
                label: `${o.doc_no} ${o.partner_name || ''} ${o.sku_code || ''}`,
              }))}
            />
          </Form.Item>
          <Space wrap>
            <Form.Item name="gross_weight" label="毛重">
              <InputNumber min={0} precision={4} style={{ width: 150 }} />
            </Form.Item>
            <Form.Item name="tare_weight" label="皮重">
              <InputNumber min={0} precision={4} style={{ width: 150 }} />
            </Form.Item>
            <Form.Item name="device_id" label="地磅设备">
              <Select allowClear options={deviceOptions} style={{ width: 200 }} />
            </Form.Item>
          </Space>
          <Space wrap>
            <Form.Item name="plate_no" label="车牌号">
              <Input style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="ticket_no" label="磅单号">
              <Input style={{ width: 180 }} placeholder="留空自动生成" />
            </Form.Item>
          </Space>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingDevice ? `编辑地磅设备 ${editingDevice.code}` : '新建地磅设备'}
        open={deviceOpen}
        onCancel={() => setDeviceOpen(false)}
        onOk={submitDevice}
        okText="保存"
        destroyOnClose
      >
        <Form form={deviceForm} layout="vertical">
          <Space wrap>
            <Form.Item name="code" label="设备编码" rules={[{ required: true }]}>
              <Input style={{ width: 180 }} />
            </Form.Item>
            <Form.Item name="name" label="设备名称" rules={[{ required: true }]}>
              <Input style={{ width: 220 }} />
            </Form.Item>
          </Space>
          <Space wrap>
            <Form.Item name="protocol" label="接入协议">
              <Select options={PROTOCOLS} style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="adapter_code" label="适配器编码">
              <Input style={{ width: 160 }} placeholder="default" />
            </Form.Item>
          </Space>
          <Form.Item name="endpoint" label="接入地址">
            <Input placeholder="如 http://192.168.1.10:8080/ticket" />
          </Form.Item>
          <Form.Item name="warehouse_id" label="所属仓库">
            <Select allowClear showSearch optionFilterProp="label" options={warehouseOptions} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default WeighManagement;