import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import {
  PlusOutlined, ReloadOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money, useUsers } from '../../components/m3/common';
import { assetApi, assetGroupApi } from '../../services/api';

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '在用', value: 'in_service' },
  { label: '已处置', value: 'retired' },
];

const STATUS_META: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  in_service: { color: 'green', text: '在用' },
  retired: { color: 'red', text: '已处置' },
};

const METHOD_OPTIONS = [
  { label: '直线法', value: 'straight_line' },
  { label: '工作量法', value: 'units' },
  { label: '双倍余额递减法', value: 'double_declining' },
  { label: '年数总和法', value: 'sum_of_years' },
];

const AssetManagement: React.FC = () => {
  const users = useUsers();

  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [groups, setGroups] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const [deliverOpen, setDeliverOpen] = useState(false);
  const [deliverTarget, setDeliverTarget] = useState<any>(null);
  const [deliverForm] = Form.useForm();

  const [regOpen, setRegOpen] = useState(false);
  const [regForm] = Form.useForm();

  const load = async (p = 1, q = keyword, status = statusFilter) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (q.trim()) params.q = q.trim();
      if (status) params.status = status;
      const res = await assetApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载资产失败');
    } finally {
      setLoading(false);
    }
  };

  const loadGroups = async () => {
    try {
      const res = await assetGroupApi.list({ page: 1, page_size: 200 });
      setGroups(res.data?.results || []);
    } catch {
      setGroups([]);
    }
  };

  useEffect(() => { load(1); loadGroups(); }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      method: 'straight_line', useful_life_months: 60, salvage_value: 0,
      total_units: 0, activate: true,
    });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await assetApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        name: data.name,
        group_id: data.group || undefined,
        method: data.method,
        acquisition_date: data.acquisition_date ? dayjs(data.acquisition_date) : undefined,
        in_service_date: data.in_service_date ? dayjs(data.in_service_date) : undefined,
        cost: Number(data.cost || 0),
        salvage_value: Number(data.salvage_value || 0),
        useful_life_months: data.useful_life_months,
        total_units: Number(data.total_units || 0),
        note: data.note,
      });
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载资产失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload: Record<string, any> = {
      name: values.name,
      group_id: values.group_id || null,
      method: values.method,
      acquisition_date: values.acquisition_date
        ? dayjs(values.acquisition_date).format('YYYY-MM-DD') : null,
      in_service_date: values.in_service_date
        ? dayjs(values.in_service_date).format('YYYY-MM-DD') : null,
      cost: values.cost || 0,
      salvage_value: values.salvage_value || 0,
      useful_life_months: values.useful_life_months || 60,
      total_units: values.total_units || 0,
      note: values.note || '',
    };
    try {
      if (editing) {
        await assetApi.update(editing.id, payload);
        message.success('资产已更新');
      } else {
        await assetApi.create({ ...payload, activate: values.activate !== false });
        message.success('资产已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doActivate = async (record: any) => {
    try {
      await assetApi.activate(record.id);
      message.success('资产已启用');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '启用失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await assetApi.remove(record.id);
      message.success('资产已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    setDetailOpen(true);
    try {
      const res = await assetApi.detail(record.id);
      setDetail(res.data);
    } catch (e: any) {
      message.error(e?.message || '加载资产详情失败');
    }
  };

  const openDeliver = (record: any) => {
    setDeliverTarget(record);
    deliverForm.resetFields();
    deliverForm.setFieldsValue({ delivery_date: dayjs() });
    setDeliverOpen(true);
  };

  const submitDeliver = async () => {
    const values = await deliverForm.validateFields();
    try {
      await assetApi.deliver(deliverTarget.id, {
        employee_id: values.employee_id,
        delivery_date: values.delivery_date
          ? dayjs(values.delivery_date).format('YYYY-MM-DD') : null,
        expected_return_date: values.expected_return_date
          ? dayjs(values.expected_return_date).format('YYYY-MM-DD') : null,
        note: values.note || '',
      });
      message.success('资产已领用');
      setDeliverOpen(false);
      if (detailOpen) openDetail({ id: deliverTarget.id });
      load(page);
    } catch (e: any) {
      message.error(e?.message || '领用失败');
    }
  };

  const openRegistration = () => {
    regForm.resetFields();
    regForm.setFieldsValue({ registration_date: dayjs() });
    setRegOpen(true);
  };

  const submitRegistration = async () => {
    const values = await regForm.validateFields();
    try {
      await assetApi.addRegistration(detail.id, {
        registration_no: values.registration_no,
        registration_date: values.registration_date
          ? dayjs(values.registration_date).format('YYYY-MM-DD') : null,
        expiry_date: values.expiry_date
          ? dayjs(values.expiry_date).format('YYYY-MM-DD') : null,
        provider: values.provider || '',
        note: values.note || '',
      });
      message.success('注册信息已添加');
      setRegOpen(false);
      openDetail({ id: detail.id });
    } catch (e: any) {
      message.error(e?.message || '添加失败');
    }
  };

  const groupOptions = groups.map((g: any) => ({
    label: `${g.code} ${g.name}`, value: g.id,
  }));

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>资产台账</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            固定资产卡片：启用后可领用、按月计提折旧并处置
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="asset:asset:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增资产</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索编号/名称"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 140 }}
          placeholder="状态"
          options={STATUS_OPTIONS}
          value={statusFilter}
          onChange={(v) => { setStatusFilter(v); load(1, keyword, v); }}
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
          { title: '资产编号', dataIndex: 'code', width: 140 },
          { title: '名称', dataIndex: 'name', width: 180 },
          { title: '分组', dataIndex: 'group_name', width: 120, render: (v: string) => v || '-' },
          {
            title: '状态', dataIndex: 'status', width: 90,
            render: (v: string) => (
              <Tag color={STATUS_META[v]?.color || 'default'}>
                {STATUS_META[v]?.text || v}
              </Tag>
            ),
          },
          { title: '原值', dataIndex: 'cost', width: 120, render: (v: any) => money(v) },
          {
            title: '累计折旧', dataIndex: 'accumulated_depreciation', width: 120,
            render: (v: any) => money(v),
          },
          {
            title: '净值', dataIndex: 'net_book_value', width: 120,
            render: (v: any) => money(v),
          },
          {
            title: '月折旧', dataIndex: 'monthly_depreciation', width: 110,
            render: (v: any) => money(v),
          },
          {
            title: '操作', key: 'action', width: 260,
            render: (_: any, record: any) => (
              <Space size={0}>
                <Button type="link" size="small" onClick={() => openDetail(record)}>详情</Button>
                <Permission required="asset:asset:update">
                  <Button
                    type="link" size="small" onClick={() => openEdit(record)}
                    disabled={record.status === 'retired'}
                  >
                    编辑
                  </Button>
                </Permission>
                {record.status === 'draft' && (
                  <Permission required="asset:asset:status">
                    <Button type="link" size="small" onClick={() => doActivate(record)}>
                      启用
                    </Button>
                  </Permission>
                )}
                {record.status === 'in_service' && (
                  <Permission required="asset:delivery:manage">
                    <Button type="link" size="small" onClick={() => openDeliver(record)}>
                      领用
                    </Button>
                  </Permission>
                )}
                {record.status === 'draft' && (
                  <Permission required="asset:asset:delete">
                    <Popconfirm title="删除该资产？" onConfirm={() => doRemove(record)}>
                      <Button type="link" size="small" danger>删除</Button>
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? '编辑资产' : '新增资产'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={720}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item
              name="name" label="资产名称"
              rules={[{ required: true, message: '请填写资产名称' }]}
            >
              <Input placeholder="如 笔记本电脑" />
            </Form.Item>
            <Form.Item name="group_id" label="资产分组">
              <Select allowClear options={groupOptions} placeholder="选择分组（带出折旧参数）" />
            </Form.Item>
            <Form.Item
              name="cost" label="原值"
              rules={[{ required: true, message: '请填写原值' }]}
            >
              <InputNumber min={0.01} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="salvage_value" label="预计残值">
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="method" label="折旧方法">
              <Select options={METHOD_OPTIONS} />
            </Form.Item>
            <Form.Item name="useful_life_months" label="使用月数">
              <InputNumber min={1} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="acquisition_date" label="购置日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="in_service_date" label="启用日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item
              name="total_units" label="预计总工作量（工作量法）"
              tooltip="仅工作量法资产需要填写"
            >
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            {!editing && (
              <Form.Item name="activate" label="创建后直接启用" valuePropName="checked">
                <Select
                  options={[{ label: '是', value: true }, { label: '否（草稿）', value: false }]}
                />
              </Form.Item>
            )}
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `${detail.code} ${detail.name}` : '资产详情'}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={760}
      >
        {detail && (
          <Tabs
            items={[
              {
                key: 'base',
                label: '基本信息',
                children: (
                  <Descriptions bordered size="small" column={2}>
                    <Descriptions.Item label="状态">
                      <Tag color={STATUS_META[detail.status]?.color || 'default'}>
                        {STATUS_META[detail.status]?.text || detail.status}
                      </Tag>
                    </Descriptions.Item>
                    <Descriptions.Item label="分组">
                      {detail.group_name || '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label="原值">{money(detail.cost)}</Descriptions.Item>
                    <Descriptions.Item label="预计残值">
                      {money(detail.salvage_value)}
                    </Descriptions.Item>
                    <Descriptions.Item label="折旧方法">
                      {detail.method_display}
                    </Descriptions.Item>
                    <Descriptions.Item label="使用月数">
                      {detail.useful_life_months}
                    </Descriptions.Item>
                    <Descriptions.Item label="累计折旧">
                      {money(detail.accumulated_depreciation)}
                    </Descriptions.Item>
                    <Descriptions.Item label="已计提月数">
                      {detail.depreciated_months || 0}
                    </Descriptions.Item>
                    <Descriptions.Item label="净值">
                      {money(detail.net_book_value)}
                    </Descriptions.Item>
                    <Descriptions.Item label="月折旧">
                      {money(detail.monthly_depreciation)}
                    </Descriptions.Item>
                    <Descriptions.Item label="最后计提期间">
                      {detail.last_depreciation_period || '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label="启用日期">
                      {detail.in_service_date || '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label="处置日期">
                      {detail.retired_date || '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label="备注" span={2}>
                      {detail.note || '-'}
                    </Descriptions.Item>
                  </Descriptions>
                ),
              },
              {
                key: 'deliveries',
                label: `领用记录（${(detail.deliveries || []).length}）`,
                children: (
                  <Table
                    rowKey="id"
                    size="small"
                    dataSource={detail.deliveries || []}
                    pagination={false}
                    columns={[
                      { title: '单号', dataIndex: 'code' },
                      { title: '领用人', dataIndex: 'employee_name' },
                      { title: '领用日期', dataIndex: 'delivery_date' },
                      {
                        title: '预计归还', dataIndex: 'expected_return_date',
                        render: (v: string) => v || '-',
                      },
                      {
                        title: '状态', dataIndex: 'status_display',
                        render: (v: string) => <Tag>{v}</Tag>,
                      },
                    ]}
                  />
                ),
              },
              {
                key: 'registrations',
                label: `注册/保修（${(detail.registrations || []).length}）`,
                children: (
                  <div>
                    <Permission required="asset:asset:update">
                      <Button
                        size="small" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                        onClick={openRegistration}
                      >
                        添加注册信息
                      </Button>
                    </Permission>
                    <Table
                      rowKey="id"
                      size="small"
                      dataSource={detail.registrations || []}
                      pagination={false}
                      columns={[
                        { title: '注册编号', dataIndex: 'registration_no' },
                        { title: '注册日期', dataIndex: 'registration_date' },
                        {
                          title: '保修到期', dataIndex: 'expiry_date',
                          render: (v: string) => v || '-',
                        },
                        { title: '服务商', dataIndex: 'provider', render: (v: string) => v || '-' },
                      ]}
                    />
                  </div>
                ),
              },
              {
                key: 'retirements',
                label: `处置记录（${(detail.retirements || []).length}）`,
                children: (
                  <Table
                    rowKey="id"
                    size="small"
                    dataSource={detail.retirements || []}
                    pagination={false}
                    columns={[
                      { title: '单号', dataIndex: 'code' },
                      { title: '处置日期', dataIndex: 'doc_date' },
                      { title: '处置收入', dataIndex: 'proceeds', render: (v: any) => money(v) },
                      { title: '损益', dataIndex: 'gain_loss', render: (v: any) => money(v) },
                      { title: '状态', dataIndex: 'doc_status_display' },
                    ]}
                  />
                ),
              },
            ]}
          />
        )}
      </Drawer>

      <Modal
        title={`资产领用 - ${deliverTarget?.code || ''}`}
        open={deliverOpen}
        onCancel={() => setDeliverOpen(false)}
        onOk={submitDeliver}
        destroyOnClose
      >
        <Form form={deliverForm} layout="vertical">
          <Form.Item
            name="employee_id" label="领用人"
            rules={[{ required: true, message: '请选择领用人' }]}
          >
            <Select
              showSearch
              optionFilterProp="label"
              options={users}
              placeholder="选择员工"
            />
          </Form.Item>
          <Form.Item name="delivery_date" label="领用日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="expected_return_date" label="预计归还日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="添加注册/保修信息"
        open={regOpen}
        onCancel={() => setRegOpen(false)}
        onOk={submitRegistration}
        destroyOnClose
      >
        <Form form={regForm} layout="vertical">
          <Form.Item
            name="registration_no" label="注册/保修编号"
            rules={[{ required: true, message: '请填写编号' }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="registration_date" label="注册日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="expiry_date" label="保修到期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="provider" label="服务商">
            <Input />
          </Form.Item>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AssetManagement;
