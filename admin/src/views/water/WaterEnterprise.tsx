import React, { useEffect, useState } from 'react';
import {
  Button, Card, Form, Input, InputNumber, Modal, Popconfirm, Select,
  Space, Table, Tabs, Tag, message,
} from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { apiClient } from '../../services/apiClient';
import { useOptions, usePagedList, UserSelect } from './shared';

const { Option } = Select;

type GroupRow = {
  id: number;
  name: string;
  code: string;
  is_enterprise: boolean;
  status: boolean;
  remark: string;
  members_count: number;
  products_count: number;
};

const GroupsTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const list = usePagedList(
    (query) => apiClient.get('/water/customer-groups/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water/customer-groups/${editing.id}/`, values);
      } else {
        await apiClient.post('/water/customer-groups/', values);
      }
      message.success('客户分组已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const remove = async (row: any) => {
    try {
      await apiClient.delete(`/water/customer-groups/${row.id}/`);
      message.success('已删除');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    { title: '分组名称', dataIndex: 'name' },
    { title: '分组编码', dataIndex: 'code', width: 130 },
    {
      title: '政企分组', dataIndex: 'is_enterprise', width: 100,
      render: (v: boolean) => <Tag color={v ? 'blue' : 'default'}>{v ? '政企' : '普通'}</Tag>,
    },
    { title: '成员数', dataIndex: 'members_count', width: 90 },
    { title: '可见商品数', dataIndex: 'products_count', width: 110 },
    {
      title: '状态', dataIndex: 'status', width: 90,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    { title: '备注', dataIndex: 'remark', ellipsis: true },
    {
      title: '操作', key: 'action', width: 130,
      render: (_: any, row: GroupRow) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setEditing(row); form.setFieldsValue(row); }}>编辑</Button>
          <Popconfirm title="确认删除该分组？" onConfirm={() => remove(row)}>
            <Button type="link" size="small" danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增分组</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        columns={columns}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
      <Modal
        title={editing?.id ? '编辑客户分组' : '新增客户分组'}
        open={!!editing}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ is_enterprise: true, status: true }}>
          <Form.Item name="name" label="分组名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="code" label="分组编码" rules={[{ required: true }]}>
            <Input placeholder="如 gov、enterprise" />
          </Form.Item>
          <Form.Item name="is_enterprise" label="是否政企分组">
            <Select><Option value={true}>政企</Option><Option value={false}>普通</Option></Select>
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select><Option value={true}>启用</Option><Option value={false}>停用</Option></Select>
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const EnterprisesTab: React.FC = () => {
  const [reloadToken, setReloadToken] = useState(0);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const groups = useOptions('/water/customer-groups/');
  const faces = useOptions('/stored-cards/faces/');
  const list = usePagedList(
    (query) => apiClient.get('/water/enterprise-customers/', query),
    {},
    reloadToken,
  );

  const submit = async () => {
    const values = await form.validateFields();
    try {
      if (editing?.id) {
        await apiClient.put(`/water/enterprise-customers/${editing.id}/`, values);
      } else {
        await apiClient.post('/water/enterprise-customers/', values);
      }
      message.success('政企客户已保存');
      setEditing(null);
      form.resetFields();
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const remove = async (row: any) => {
    try {
      await apiClient.delete(`/water/enterprise-customers/${row.id}/`);
      message.success('已删除');
      setReloadToken((v) => v + 1);
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const columns = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    {
      title: '客户账号', dataIndex: 'username', width: 160,
      render: (v: string, row: any) => `${v || '-'}${row.user_name ? `（${row.user_name}）` : ''}`,
    },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    { title: '企业名称', dataIndex: 'company_name', width: 200 },
    { title: '统一社会信用代码', dataIndex: 'unified_social_code', width: 190 },
    { title: '联系人', dataIndex: 'contact_name', width: 100 },
    { title: '联系电话', dataIndex: 'contact_phone', width: 130 },
    {
      title: '客户分组', dataIndex: 'customer_group_name', width: 120,
      render: (v: string) => v || '未设置',
    },
    { title: '授信额度', dataIndex: 'credit_limit', width: 110 },
    {
      title: '企业储值卡面', dataIndex: 'stored_card_face_names', width: 200,
      render: (v: string[]) => (v?.length ? v.join('、') : '-'),
    },
    {
      title: '状态', dataIndex: 'status', width: 80,
      render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 130,
      render: (_: any, row: any) => (
        <Space>
          <Button
            type="link"
            size="small"
            onClick={() => {
              setEditing(row);
              form.setFieldsValue({
                ...row,
                stored_card_faces: row.stored_card_faces || [],
                customer_group: row.customer_group || undefined,
              });
            }}
          >
            编辑
          </Button>
          <Popconfirm title="确认删除该政企客户？" onConfirm={() => remove(row)}>
            <Button type="link" size="small" danger>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Space style={{ marginBottom: 16 }}>
        <Button icon={<ReloadOutlined />} onClick={() => setReloadToken((v) => v + 1)}>刷新</Button>
        <Button type="primary" onClick={() => { setEditing({}); form.resetFields(); }}>新增政企客户</Button>
      </Space>
      <Table
        size="middle"
        rowKey="id"
        loading={list.loading}
        dataSource={list.rows}
        columns={columns}
        scroll={{ x: 1600 }}
        pagination={{ current: list.page, pageSize: 20, total: list.total, onChange: list.setPage }}
      />
      <Modal
        title={editing?.id ? '编辑政企客户' : '新增政企客户'}
        open={!!editing}
        width={720}
        onOk={submit}
        onCancel={() => setEditing(null)}
        destroyOnClose
      >
        <Form form={form} layout="vertical" initialValues={{ status: true, credit_limit: 0 }}>
          <Form.Item name="user" label="客户账号" rules={[{ required: true }]}>
            <UserSelect style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="company_name" label="企业名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="unified_social_code" label="统一社会信用代码"><Input /></Form.Item>
          <Form.Item name="contact_name" label="联系人"><Input /></Form.Item>
          <Form.Item name="contact_phone" label="联系电话"><Input /></Form.Item>
          <Form.Item name="customer_group" label="客户分组" tooltip="保存后会同步更新客户账号的客户分组">
            <Select allowClear options={groups.map((row) => ({ value: row.id, label: row.name }))} />
          </Form.Item>
          <Form.Item name="credit_limit" label="企业授信额度">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="stored_card_faces" label="企业储值卡面">
            <Select
              mode="multiple"
              allowClear
              options={faces.map((row) => ({
                value: row.id,
                label: `${row.name}（${row.face_value} 元）`,
              }))}
            />
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select><Option value={true}>启用</Option><Option value={false}>停用</Option></Select>
          </Form.Item>
          <Form.Item name="remark" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

const ProductScopeTab: React.FC = () => {
  const groups = useOptions('/water/customer-groups/');
  const [groupId, setGroupId] = useState<number | undefined>(undefined);
  const [rows, setRows] = useState<any[]>([]);
  const [selected, setSelected] = useState<React.Key[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const load = async (group?: number) => {
    setLoading(true);
    try {
      const [productsRes, scopedRes] = await Promise.all([
        apiClient.get('/products/', { page_size: 500 }),
        apiClient.get('/water/product-scope/', { group }),
      ]);
      const products = productsRes.data?.results || productsRes.data || [];
      const scopedIds = new Set<number>((scopedRes.data?.results || []).map((row: any) => row.id));
      setRows(products.map((row: any) => ({ ...row, scoped: scopedIds.has(row.id) })));
      setSelected(products.filter((row: any) => scopedIds.has(row.id)).map((row: any) => row.id));
    } catch (error: any) {
      message.error(error?.message || '商品范围加载失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(groupId); }, [groupId]); // eslint-disable-line react-hooks/exhaustive-deps

  const save = async () => {
    setSaving(true);
    try {
      const res = await apiClient.post('/water/product-scope/', {
        group: groupId,
        product_ids: selected,
      });
      message.success(`已更新 ${res.data?.updated ?? selected.length} 个商品的可见范围`);
      load(groupId);
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <Space style={{ marginBottom: 16 }} wrap>
        <Select
          style={{ width: 260 }}
          allowClear
          placeholder="普通客户（未设置分组）"
          value={groupId}
          onChange={setGroupId}
          options={groups.map((row) => ({ value: row.id, label: `${row.name}${row.is_enterprise ? '（政企）' : ''}` }))}
        />
        <Button icon={<ReloadOutlined />} onClick={() => load(groupId)}>刷新</Button>
        <Button type="primary" loading={saving} onClick={save}>保存可见范围</Button>
        <span style={{ color: '#8c8c8c' }}>
          勾选的商品仅对该分组客户可见；未勾选则从该分组可见范围移除
        </span>
      </Space>
      <Table
        size="small"
        rowKey="id"
        loading={loading}
        dataSource={rows}
        rowSelection={{ selectedRowKeys: selected, onChange: setSelected }}
        pagination={{ pageSize: 50 }}
        columns={[
          { title: '商品ID', dataIndex: 'id', width: 90 },
          { title: '商品名称', dataIndex: 'title' },
          { title: '价格', dataIndex: 'price', width: 110 },
          {
            title: '当前可见分组', dataIndex: 'scoped', width: 130,
            render: (v: boolean) => <Tag color={v ? 'green' : 'default'}>{v ? '本分组可见' : '未设置'}</Tag>,
          },
        ]}
      />
    </div>
  );
};

const WaterEnterprise: React.FC = () => (
  <Card title="政企客户与商品隔离" bodyStyle={{ paddingTop: 8 }}>
    <Tabs
      items={[
        { key: 'groups', label: '客户分组', children: <GroupsTab /> },
        { key: 'enterprises', label: '政企客户', children: <EnterprisesTab /> },
        { key: 'scope', label: '商品可见范围', children: <ProductScopeTab /> },
      ]}
    />
  </Card>
);

export default WaterEnterprise;