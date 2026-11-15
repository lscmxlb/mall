import React, { useEffect, useMemo, useState } from 'react';
import { Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Switch, Table, Tag, TreeSelect, message } from 'antd';
import { ApartmentOutlined, DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { deptApi, orgApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface DeptRow {
  id: number;
  org: number | null;
  org_name: string;
  parent: number | null;
  name: string;
  status: boolean;
  sort_order: number;
  children?: DeptRow[];
}

const toTree = (rows: DeptRow[]): DeptRow[] => {
  const byParent = new Map<number | null, DeptRow[]>();
  rows.forEach((row) => {
    const key = row.parent ?? null;
    byParent.set(key, [...(byParent.get(key) || []), { ...row }]);
  });
  const build = (parent: number | null): DeptRow[] =>
    (byParent.get(parent) || [])
      .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id)
      .map((row) => {
        const children = build(row.id);
        return children.length ? { ...row, children } : row;
      });
  return build(null);
};

const DeptManagement: React.FC = () => {
  const [rows, setRows] = useState<DeptRow[]>([]);
  const [orgs, setOrgs] = useState<any[]>([]);
  const [orgFilter, setOrgFilter] = useState<number | undefined>();
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<DeptRow | null>(null);
  const [form] = Form.useForm();

  const visibleRows = useMemo(
    () => (orgFilter ? rows.filter((row) => row.org === orgFilter) : rows),
    [rows, orgFilter],
  );
  const treeData = useMemo(() => toTree(visibleRows), [visibleRows]);
  const parentOptions = useMemo(
    () => rows.filter((row) => row.id !== editing?.id).map((row) => ({ title: row.name, value: row.id })),
    [rows, editing],
  );

  const fetchAll = async () => {
    setLoading(true);
    try {
      const [deptRes, orgRes]: any[] = await Promise.all([deptApi.list(), orgApi.list()]);
      setRows(deptRes.data?.results || []);
      setOrgs(orgRes.data?.results || []);
    } catch {
      message.error('获取部门列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ status: true, sort_order: 0, org: orgFilter });
    setModalOpen(true);
  };

  const openEdit = (record: DeptRow) => {
    setEditing(record);
    form.setFieldsValue({
      org: record.org,
      parent: record.parent,
      name: record.name,
      status: record.status,
      sort_order: record.sort_order,
    });
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    try {
      if (editing) {
        await deptApi.update(editing.id, values);
        message.success('部门已更新');
      } else {
        await deptApi.create(values);
        message.success('部门已创建');
      }
      setModalOpen(false);
      fetchAll();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleDelete = async (record: DeptRow) => {
    try {
      await deptApi.delete(record.id);
      message.success('部门已删除');
      fetchAll();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const columns = [
    { title: '部门名称', dataIndex: 'name', key: 'name' },
    { title: '所属组织', dataIndex: 'org_name', key: 'org_name', render: (v: string) => v || '-' },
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
      width: 240,
      render: (_: any, record: DeptRow) => (
        <Space>
          <Permission required="settings:dept:update">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="settings:dept:delete">
            <Popconfirm title="确认删除该部门？" onConfirm={() => handleDelete(record)}>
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
        <h2 style={{ margin: 0 }}><ApartmentOutlined /> 部门管理</h2>
        <Space>
          <Select
            allowClear
            placeholder="按组织筛选"
            style={{ width: 200 }}
            value={orgFilter}
            onChange={setOrgFilter}
            options={orgs.map((org) => ({ label: org.name, value: org.id }))}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchAll}>刷新</Button>
          <Permission required="settings:dept:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建部门</Button>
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
        title={editing ? '编辑部门' : '新建部门'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="name" label="部门名称" rules={[{ required: true, message: '请输入部门名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="org" label="所属组织">
            <Select
              allowClear
              placeholder="请选择所属组织"
              options={orgs.map((org) => ({ label: `${org.name}（${org.code}）`, value: org.id }))}
            />
          </Form.Item>
          <Form.Item name="parent" label="上级部门">
            <TreeSelect allowClear placeholder="留空为顶级部门" treeData={parentOptions} />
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

export default DeptManagement;
