import React, { useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Switch, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { amountText, useOptions, usePagedList, UserSelect } from './shared';

const { Option } = Select;

const STATUS_LABEL: Record<string, string> = {
  true: '启用', false: '停用',
};

const clean = (filters: Record<string, any>) => {
  const params: Record<string, any> = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params[key] = value;
  });
  return params;
};

const StoreSelect: React.FC<{
  value?: number;
  onChange?: (value: number | undefined) => void;
  style?: React.CSSProperties;
  allowClear?: boolean;
}> = ({ value, onChange, style, allowClear = true }) => {
  const stores = useOptions('/store/admin/list/');
  return (
    <Select
      allowClear={allowClear}
      showSearch
      optionFilterProp="label"
      value={value}
      onChange={onChange}
      style={style || { width: 200 }}
      placeholder="选择门店"
      options={stores.map((row: any) => ({ value: row.id, label: row.name }))}
    />
  );
};

const DeliveryMenTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/delivery-men/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water-delivery/delivery-men/${editing.id}/`, values);
      } else {
        await apiClient.post('/water-delivery/delivery-men/', values);
      }
      message.success('配送员已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '姓名', dataIndex: 'name', width: 110 },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    { title: '门店', dataIndex: 'store_name', width: 150 },
    { title: '系统账号', dataIndex: 'user_name', width: 120, render: (v: string) => v || '-' },
    {
      title: '性别', dataIndex: 'gender', width: 70,
      render: (v: number) => (v === 1 ? '男' : v === 2 ? '女' : '-'),
    },
    { title: '年龄', dataIndex: 'age', width: 70 },
    { title: '累计配送', dataIndex: 'total_deliveries', width: 100 },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{STATUS_LABEL[String(v)]}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 90, fixed: 'right' as const,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => { setEditing(row); form.setFieldsValue(row); }}
        >
          编辑
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="姓名 / 手机号 / 账号"
          onSearch={(value) => setFilters((prev) => ({ ...prev, keyword: value }))}
        />
        <StoreSelect
          value={filters.store}
          onChange={(value) => setFilters((prev) => ({ ...prev, store: value }))}
        />
        <Select
          allowClear
          style={{ width: 120 }}
          placeholder="在职状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value="true">在职</Option>
          <Option value="false">离职</Option>
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增配送员</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1050 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={editing?.id ? '编辑配送员' : '新增配送员'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ gender: 0, age: 0, status: true }}>
          <Form.Item name="name" label="姓名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="手机号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="store" label="所属门店">
            <StoreSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="user" label="绑定系统账号">
            <UserSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="gender" label="性别">
            <Select>
              <Option value={0}>未填</Option>
              <Option value={1}>男</Option>
              <Option value={2}>女</Option>
            </Select>
          </Form.Item>
          <Form.Item name="age" label="年龄">
            <InputNumber min={0} max={120} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="id_card" label="身份证号">
            <Input />
          </Form.Item>
          <Form.Item name="status" label="在职" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const CompaniesTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/logistics-companies/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water-delivery/logistics-companies/${editing.id}/`, values);
      } else {
        await apiClient.post('/water-delivery/logistics-companies/', values);
      }
      message.success('车队已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '车队名称', dataIndex: 'company_name', width: 190 },
    { title: '联系人', dataIndex: 'contact_name', width: 110 },
    { title: '登录手机号', dataIndex: 'phone', width: 140 },
    { title: '车辆数', dataIndex: 'vehicle_count', width: 90 },
    { title: '关联门店', dataIndex: 'store', width: 100 },
    { title: '地址', dataIndex: 'address', ellipsis: true },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{STATUS_LABEL[String(v)]}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => { setEditing(row); form.setFieldsValue(row); }}
        >
          编辑
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="车队名称 / 手机号"
          onSearch={(value) => setFilters((prev) => ({ ...prev, keyword: value }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增车队</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1000 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={editing?.id ? '编辑车队' : '新增车队'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: true }}>
          <Form.Item name="company_name" label="车队名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="contact_name" label="联系人">
            <Input />
          </Form.Item>
          <Form.Item name="phone" label="登录手机号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="address" label="地址">
            <Input />
          </Form.Item>
          <Form.Item name="store" label="关联移动门店">
            <StoreSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const VehiclesTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const companies = useOptions('/water-delivery/logistics-companies/');
  const deliveryMen = useOptions('/water-delivery/delivery-men/');
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/vehicles/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water-delivery/vehicles/${editing.id}/`, values);
      } else {
        await apiClient.post('/water-delivery/vehicles/', values);
      }
      message.success('车辆已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '车牌号', dataIndex: 'plate_no', width: 120 },
    { title: '备注名', dataIndex: 'vehicle_name', width: 120 },
    { title: '所属车队', dataIndex: 'company_name', width: 170 },
    { title: '门店', dataIndex: 'store_name', width: 130 },
    { title: '当前司机', dataIndex: 'driver_name', width: 110 },
    { title: '配送费/桶', dataIndex: 'vehicle_delivery_fee', width: 110, render: amountText },
    { title: '补贴/桶', dataIndex: 'vehicle_subsidy', width: 100, render: amountText },
    {
      title: '围栏', key: 'fence', width: 150,
      render: (_: any, row: any) => (
        row.fence_enabled ? `已启用 ${row.fence_radius}m` : <span style={{ color: '#bfbfbf' }}>未启用</span>
      ),
    },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{STATUS_LABEL[String(v)]}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => { setEditing(row); form.setFieldsValue(row); }}
        >
          编辑
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 200 }}
          placeholder="车牌号 / 备注名"
          onSearch={(value) => setFilters((prev) => ({ ...prev, keyword: value }))}
        />
        <Select
          allowClear
          style={{ width: 190 }}
          placeholder="所属车队"
          value={filters.company}
          onChange={(value) => setFilters((prev) => ({ ...prev, company: value }))}
          options={companies.map((row: any) => ({ value: row.id, label: row.company_name }))}
        />
        <Select
          allowClear
          style={{ width: 120 }}
          placeholder="车辆状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value="true">启用</Option>
          <Option value="false">停用</Option>
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增车辆</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1250 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={editing?.id ? '编辑车辆' : '新增车辆'}
        open={!!editing}
        width={680}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form
          form={form}
          layout="vertical"
          initialValues={{
            status: true, fence_enabled: false, fence_radius: 3000,
            vehicle_delivery_fee: 2, vehicle_subsidy: 0.5, vehicle_pickup_fee: 0,
          }}
        >
          <Form.Item name="company" label="所属车队" rules={[{ required: true }]}>
            <Select options={companies.map((row: any) => ({ value: row.id, label: row.company_name }))} />
          </Form.Item>
          <Form.Item name="plate_no" label="车牌号" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="vehicle_name" label="车辆备注名">
            <Input />
          </Form.Item>
          <Form.Item name="store" label="关联移动门店">
            <StoreSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="current_driver" label="当前司机">
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              options={deliveryMen.map((row: any) => ({
                value: row.id, label: `${row.name}（${row.phone}）`,
              }))}
            />
          </Form.Item>
          <Form.Item name="vehicle_delivery_fee" label="配送费（元/桶）">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="vehicle_subsidy" label="车补贴（元/桶）">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="vehicle_pickup_fee" label="自提费（元/桶）">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="fence_enabled" label="启用派单围栏" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="fence_radius" label="围栏半径（米）">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const InventoryTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [adjusting, setAdjusting] = useState<any>(null);
  const [form] = Form.useForm();
  const vehicles = useOptions('/water-delivery/vehicles/');
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/vehicle-inventory/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (adjusting?.id) {
        await apiClient.post(`/water-delivery/vehicle-inventory/${adjusting.id}/adjust/`, values);
      } else {
        await apiClient.post(
          `/water-delivery/vehicles/${values.vehicle}/adjust_inventory/`,
          values,
        );
      }
      message.success('车辆库存已调整');
      setAdjusting(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '调整失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '车辆', dataIndex: 'vehicle_plate', width: 130 },
    {
      title: '商品', key: 'product', width: 150,
      render: (_: any, row: any) => (row.product_key === 0 ? '空桶汇总' : (row.product_name || row.product_key)),
    },
    { title: '当前满桶', dataIndex: 'current_stock', width: 100 },
    { title: '累计入', dataIndex: 'total_in', width: 90 },
    { title: '累计出', dataIndex: 'total_out', width: 90 },
    { title: '当前空桶', dataIndex: 'empty_current', width: 100 },
    { title: '空桶入', dataIndex: 'empty_total_in', width: 90 },
    { title: '空桶出', dataIndex: 'empty_total_out', width: 90 },
    {
      title: '操作', key: 'action', width: 90,
      render: (_: any, row: any) => (
        <Button
          type="link"
          size="small"
          onClick={() => { setAdjusting(row); form.resetFields(); }}
        >
          调整
        </Button>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          style={{ width: 190 }}
          placeholder="按车辆筛选"
          value={filters.vehicle}
          onChange={(value) => setFilters((prev) => ({ ...prev, vehicle: value }))}
          options={vehicles.map((row: any) => ({ value: row.id, label: row.plate_no }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setAdjusting({}); form.resetFields(); }}>
          调整车辆库存
        </Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1100 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={adjusting?.id ? `调整库存 - ${adjusting.vehicle_plate}` : '调整车辆库存'}
        open={!!adjusting}
        onOk={submit}
        onCancel={() => setAdjusting(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ product_key: 0, stock_delta: 0, empty_delta: 0 }}>
          {!adjusting?.id && (
            <Form.Item name="vehicle" label="车辆" rules={[{ required: true }]}>
              <Select options={vehicles.map((row: any) => ({ value: row.id, label: row.plate_no }))} />
            </Form.Item>
          )}
          <Form.Item
            name="product_key"
            label="商品 ID（0 表示空桶聚合行）"
            rules={[{ required: true }]}
          >
            <InputNumber min={0} style={{ width: '100%' }} disabled={!!adjusting?.id} />
          </Form.Item>
          <Form.Item name="product_name" label="商品名称">
            <Input allowClear />
          </Form.Item>
          <Form.Item name="stock_delta" label="满桶变化（正数入库，负数出库）">
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="empty_delta" label="空桶变化（正数回收，负数移交）">
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="allow_negative" label="允许负库存" valuePropName="checked">
            <Switch />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const ReturnsTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();
  const vehicles = useOptions('/water-delivery/vehicles/');
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/vehicle-returns/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post('/water-delivery/vehicle-returns/', values);
      message.success('空桶移交单已提交');
      setCreating(false);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '提交失败');
    }
  };

  const confirm = async (row: any, approve: boolean) => {
    try {
      await apiClient.post(`/water-delivery/vehicle-returns/${row.id}/confirm/`, { approve });
      message.success(approve ? '已确认回收' : '已驳回');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '车辆', dataIndex: 'vehicle_plate', width: 130 },
    { title: '车队', dataIndex: 'company', width: 90 },
    { title: '空桶数', dataIndex: 'quantity', width: 90 },
    { title: '接收水厂', dataIndex: 'factory_id', width: 100 },
    {
      title: '状态', dataIndex: 'status', width: 160,
      render: (v: number, row: any) => (
        <Tag color={v === 1 ? 'green' : v === 2 ? 'red' : 'orange'}>
          {row.status_display || v}
        </Tag>
      ),
    },
    { title: '提交时间', dataIndex: 'submit_time', width: 180 },
    { title: '确认时间', dataIndex: 'confirm_time', width: 180 },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    {
      title: '操作', key: 'action', width: 160, fixed: 'right' as const,
      render: (_: any, row: any) => row.status === 0 ? (
        <Space>
          <Popconfirm title="确认接收该批空桶？" onConfirm={() => confirm(row, true)}>
            <Button type="link" size="small">确认回收</Button>
          </Popconfirm>
          <Popconfirm title="驳回该移交单？" onConfirm={() => confirm(row, false)}>
            <Button type="link" size="small" danger>驳回</Button>
          </Popconfirm>
        </Space>
      ) : null,
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          showSearch
          optionFilterProp="label"
          style={{ width: 190 }}
          placeholder="按车辆筛选"
          value={filters.vehicle}
          onChange={(value) => setFilters((prev) => ({ ...prev, vehicle: value }))}
          options={vehicles.map((row: any) => ({ value: row.id, label: row.plate_no }))}
        />
        <Select
          allowClear
          style={{ width: 170 }}
          placeholder="状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value={0}>待确认</Option>
          <Option value={1}>已确认</Option>
          <Option value={2}>已驳回</Option>
        </Select>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setCreating(true); form.resetFields(); }}>提交空桶移交</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1150 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title="提交空桶移交"
        open={creating}
        onOk={submit}
        onCancel={() => setCreating(false)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ factory_id: 0 }}>
          <Form.Item name="vehicle" label="车辆" rules={[{ required: true }]}>
            <Select
              showSearch
              optionFilterProp="label"
              options={vehicles.map((row: any) => ({ value: row.id, label: row.plate_no }))}
            />
          </Form.Item>
          <Form.Item name="quantity" label="移交空桶数" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="factory_id" label="接收水厂 ID">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="remark" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const FloorFeesTab: React.FC = () => {
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [reloadToken, setReloadToken] = useState(0);
  const [paying, setPaying] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water-delivery/floor-fees/', query),
    clean(filters),
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      await apiClient.post(`/water-delivery/floor-fees/${paying.id}/pay/`, values);
      message.success('楼层费已标记支付');
      setPaying(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '配送单号', dataIndex: 'delivery_order_sn', width: 160 },
    { title: '客户', dataIndex: 'user_name', width: 110 },
    { title: '楼层', dataIndex: 'floor', width: 80 },
    {
      title: '电梯', dataIndex: 'has_elevator', width: 80,
      render: (v: boolean) => (v ? '有' : '无'),
    },
    { title: '单桶费', dataIndex: 'unit_fee', width: 100, render: amountText },
    { title: '桶数', dataIndex: 'buckets', width: 80 },
    { title: '补收金额', dataIndex: 'fee_amount', width: 110, render: amountText },
    {
      title: '状态', dataIndex: 'status', width: 100,
      render: (v: number, row: any) => (
        <Tag color={v === 1 ? 'green' : v === 2 ? 'default' : 'orange'}>
          {row.status_display || v}
        </Tag>
      ),
    },
    { title: '支付单号', dataIndex: 'pay_order_id', width: 140 },
    { title: '配送员', dataIndex: 'delivery_man_name', width: 110 },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, row: any) => row.status === 0 ? (
        <Button type="link" size="small" onClick={() => { setPaying(row); form.resetFields(); }}>
          标记支付
        </Button>
      ) : null,
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          allowClear
          style={{ width: 130 }}
          placeholder="状态"
          value={filters.status}
          onChange={(value) => setFilters((prev) => ({ ...prev, status: value }))}
        >
          <Option value={0}>待支付</Option>
          <Option value={1}>已支付</Option>
          <Option value={2}>已作废</Option>
        </Select>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="配送单号 / 客户"
          onSearch={(value) => setFilters((prev) => ({ ...prev, keyword: value }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        columns={columns}
        dataSource={list.rows}
        scroll={{ x: 1350 }}
        pagination={{
          current: list.page,
          pageSize: 20,
          total: list.total,
          showTotal: (total) => `共 ${total} 条`,
          onChange: list.setPage,
        }}
      />

      <Modal
        title={`楼层费收款 - ${paying?.delivery_order_sn || ''}`}
        open={!!paying}
        onOk={submit}
        onCancel={() => setPaying(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <Form.Item name="pay_order_id" label="支付单号（线下收款可填流水号）">
            <Input allowClear />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const WaterLogistics: React.FC = () => (
  <Card title="配送履约与运力" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'delivery-men', label: '配送员', children: <DeliveryMenTab /> },
        { key: 'companies', label: '车队', children: <CompaniesTab /> },
        { key: 'vehicles', label: '车辆（移动仓）', children: <VehiclesTab /> },
        { key: 'inventory', label: '车辆库存', children: <InventoryTab /> },
        { key: 'returns', label: '空桶回收', children: <ReturnsTab /> },
        { key: 'floor-fees', label: '楼层费补收', children: <FloorFeesTab /> },
      ]}
    />
  </Card>
);

export default WaterLogistics;