import React, { useEffect, useMemo, useState } from 'react';
import { Button, Form, Input, InputNumber, Modal, Popconfirm, Space, Switch, Table, Tag, TreeSelect, message } from 'antd';
import { ApartmentOutlined, DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { orgApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface OrgRow {
  id: number;
  code: string;
  name: string;
  parent: number | null;
  parent_name: string;
  is_default: boolean;
  status: boolean;
  sort_order: number;
  department_count: number;
  children?: OrgRow[];
}

const toTree = (rows: OrgRow[]): OrgRow[] => {
  const byParent = new Map<number | null, OrgRow[]>();
  rows.forEach((row) => {
    const key = row.parent ?? null;
    byParent.set(key, [...(byParent.get(key) || []), { ...row }]);
  });
  const build = (parent: number | null): OrgRow[] =>
    (byParent.get(parent) || [])
      .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
      .map((row) => {
        const children = build(row.id);
        return children.length ? { ...row, children } : row;
      });
  return build(null);
};

const OrgManagement: React.FC = () => {
  const [rows, setRows] = useState<OrgRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<OrgRow | null>(null);
  const [form] = Form.useForm();

  const treeData = useMemo(() => toTree(rows), [rows]);
  const treeSelectData = useMemo(() => {
    const walk = (items: OrgRow[]): any[] =>
      items.map((item) => ({
        title: `${item.name}（${item.code}）`,
        value: item.id,
        children: item.children ? walk(item.children) : undefined,
      }));
    return walk(treeData);
  }, [treeData]);

  const fetchRows = async () => {
    setLoading(true);
    try {
      const res: any = await orgApi.list();
      setRows(res.data?.results || []);
    } catch {
      message.error('获取组织列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRows();
  }, []);

  const openCreate = (parent?: OrgRow) => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ is_default: false, status: true, sort_order: 0, parent: parent?.id });
    setModalOpen(true);
  };

  const openEdit = (record: OrgRow) => {
    setEditing(record);
    form.setFieldsValue({
      code: record.code,
      name: record.name,
      parent: record.parent,
      is_default: record.is_default,
      status: record.status,
      sort_order: record.sort_order,
    });
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    try {
      if (editing) {
        await orgApi.update(editing.id, values);
        message.success('组织已更新');
      } else {
        await orgApi.create(values);
        message.success('组织已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleDelete = async (record: OrgRow) => {
    try {
      await orgApi.delete(record.id);
      message.success('组织已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const columns = [
    { title: '组织编码', dataIndex: 'code', key: 'code', width: 160, render: (v: string) => <Tag>{v}</Tag> },
    { title: '组织名称', dataIndex: 'name', key: 'name' },
    {
      title: '默认',
      dataIndex: 'is_default',
      key: 'is_default',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="blue">默认</Tag> : '-'),
    },
    { title: '部门数', dataIndex: 'department_count', key: 'department_count', width: 90 },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 80 },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>),
    },
    {
      title: '操作',
      key: 'action',
      width: 260,
      render: (_: any, record: OrgRow) => (
        <Space>
          <Permission required="settings:org:create">
            <Button size="small" icon={<PlusOutlined />} onClick={() => openCreate(record)}>子组织</Button>
          </Permission>
          <Permission required="settings:org:update">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="settings:org:delete">
            <Popconfirm title="确认删除该组织？" onConfirm={() => handleDelete(record)}>
              <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><ApartmentOutlined /> 组织管理</h2>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="settings:org:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => openCreate()}>新建组织</Button>
          </Permission>
        </Space>
      </div>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={treeData}
        loading={loading}
        pagination={false}
        defaultExpandAllRows
      />

      <Modal
        title={editing ? '编辑组织' : '新建组织'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            name="code"
            label="组织编码"
            rules={[
              { required: true, message: '请输入组织编码' },
              { pattern: /^[A-Za-z][A-Za-z0-9_]*$/, message: '字母开头，仅支持字母/数字/下划线' },
            ]}
          >
            <Input placeholder="如 EAST" disabled={!!editing} />
          </Form.Item>
          <Form.Item name="name" label="组织名称" rules={[{ required: true, message: '请输入组织名称' }]}>
            <Input placeholder="如 华东大区" />
          </Form.Item>
          <Form.Item name="parent" label="上级组织">
            <TreeSelect
              allowClear
              placeholder="留空为顶级组织"
              treeData={treeSelectData.filter((node) => node.value !== editing?.id)}
              treeDefaultExpandAll
            />
          </Form.Item>
          <Form.Item name="is_default" label="设为默认组织" valuePropName="checked" extra="默认组织用于未配置组织的账号兜底">
            <Switch disabled={editing?.is_default} />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber style={{ width: '100%' }} precision={0} />
          </Form.Item>
          <Form.Item name="status" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default OrgManagement;
