import React, { useEffect, useMemo, useState } from 'react';
import { Button, Form, Input, Modal, Select, Space, Table, Tag, message } from 'antd';
import { EditOutlined, TeamOutlined } from '@ant-design/icons';
import { deptApi, orgApi, staffApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface StaffRow {
  id: number;
  username: string;
  name: string;
  is_active: boolean;
  is_superuser: boolean;
  roles: string[];
  org_id: number | null;
  org_name: string;
  department_id: number | null;
  department_name: string;
}

const StaffScope: React.FC = () => {
  const [rows, setRows] = useState<StaffRow[]>([]);
  const [orgs, setOrgs] = useState<any[]>([]);
  const [depts, setDepts] = useState<any[]>([]);
  const [keyword, setKeyword] = useState('');
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<StaffRow | null>(null);
  const [orgId, setOrgId] = useState<number | null>(null);
  const [form] = Form.useForm();

  const deptOptions = useMemo(
    () => depts.filter((dept) => !orgId || dept.org === orgId),
    [depts, orgId],
  );

  const fetchAll = async (q = keyword) => {
    setLoading(true);
    try {
      const [staffRes, orgRes, deptRes]: any[] = await Promise.all([
        staffApi.list(q ? { q } : undefined),
        orgApi.list(),
        deptApi.list(),
      ]);
      setRows(staffRes.data?.results || []);
      setOrgs(orgRes.data?.results || []);
      setDepts(deptRes.data?.results || []);
    } catch {
      message.error('获取员工列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll('');
  }, []);

  const openEdit = (record: StaffRow) => {
    setEditing(record);
    setOrgId(record.org_id);
    form.setFieldsValue({ org_id: record.org_id, department_id: record.department_id });
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    if (!editing) return;
    try {
      await staffApi.updateScope(editing.id, {
        org_id: values.org_id ?? null,
        department_id: values.department_id ?? null,
      });
      message.success('归属已更新');
      setModalOpen(false);
      fetchAll();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const columns = [
    { title: '用户名', dataIndex: 'username', key: 'username', width: 160 },
    { title: '姓名', dataIndex: 'name', key: 'name', width: 120, render: (v: string) => v || '-' },
    {
      title: '角色',
      dataIndex: 'roles',
      key: 'roles',
      render: (roles: string[]) =>
        roles.length ? roles.map((role) => <Tag key={role}>{role}</Tag>) : <Tag color="orange">未分配角色</Tag>,
    },
    { title: '所属组织', dataIndex: 'org_name', key: 'org_name', render: (v: string) => v || '-' },
    { title: '所属部门', dataIndex: 'department_name', key: 'department_name', render: (v: string) => v || '-' },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag color="red">禁用</Tag>),
    },
    {
      title: '操作',
      key: 'action',
      width: 140,
      render: (_: any, record: StaffRow) => (
        <Permission required="settings:staff:update">
          <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>设置归属</Button>
        </Permission>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <h2 style={{ margin: 0 }}><TeamOutlined /> 员工归属</h2>
        <Input.Search
          allowClear
          placeholder="搜索用户名/姓名"
          style={{ width: 260 }}
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={(value) => fetchAll(value)}
        />
      </div>

      <Table rowKey="id" columns={columns} dataSource={rows} loading={loading} pagination={{ pageSize: 20 }} />

      <Modal
        title={`设置归属 - ${editing?.username || ''}`}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="org_id" label="所属组织">
            <Select
              allowClear
              placeholder="未配置则按默认组织兜底"
              options={orgs.map((org) => ({ label: `${org.name}（${org.code}）`, value: org.id }))}
              onChange={(value) => {
                setOrgId(value ?? null);
                form.setFieldValue('department_id', undefined);
              }}
            />
          </Form.Item>
          <Form.Item name="department_id" label="所属部门">
            <Select
              allowClear
              placeholder="请选择部门"
              options={deptOptions.map((dept) => ({ label: dept.name, value: dept.id }))}
            />
          </Form.Item>
          <Space>
            <Button type="primary" htmlType="submit">保存</Button>
            <Button onClick={() => setModalOpen(false)}>取消</Button>
          </Space>
        </Form>
      </Modal>
    </div>
  );
};

export default StaffScope;
