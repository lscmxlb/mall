import React, { useEffect, useMemo, useState } from 'react';
import { Button, Card, Form, Input, Modal, Popconfirm, Select, Space, Switch, Table, Tag, message } from 'antd';
import { DeleteOutlined, EditOutlined, PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { accountingApi } from '../../services/api';
import Permission from '../../components/auth/Permission';

interface AccountRow {
  id: number;
  code: string;
  name: string;
  standard: string;
  standard_display: string;
  account_type: string;
  account_type_display: string;
  direction: string;
  direction_display: string;
  parent: number | null;
  parent_name: string;
  is_summary: boolean;
  is_active: boolean;
  description: string;
  children?: AccountRow[];
}

const STANDARDS = [
  { label: '企业会计准则（2024）', value: 'cas2024' },
  { label: '小企业会计准则', value: 'small_business' },
];

const ACCOUNT_TYPES = [
  { label: '资产', value: 'asset' },
  { label: '负债', value: 'liability' },
  { label: '共同', value: 'common' },
  { label: '所有者权益', value: 'equity' },
  { label: '成本', value: 'cost' },
  { label: '收入', value: 'revenue' },
  { label: '费用', value: 'expense' },
];

const buildTree = (rows: AccountRow[]): AccountRow[] => {
  const map = new Map<number, AccountRow>();
  rows.forEach((row) => map.set(row.id, { ...row, children: [] }));
  const roots: AccountRow[] = [];
  rows.forEach((row) => {
    const node = map.get(row.id)!;
    const parent = row.parent ? map.get(row.parent) : undefined;
    if (parent) parent.children!.push(node);
    else roots.push(node);
  });
  return roots;
};

const AccountManagement: React.FC = () => {
  const [rows, setRows] = useState<AccountRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [standardFilter, setStandardFilter] = useState<string | undefined>();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<AccountRow | null>(null);
  const [form] = Form.useForm();
  const [expandedKeys, setExpandedKeys] = useState<React.Key[]>([]);
  const accountType = Form.useWatch('account_type', form);
  const formStandard = Form.useWatch('standard', form);

  const fetchRows = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (keyword.trim()) params.search = keyword.trim();
      if (typeFilter) params.account_type = typeFilter;
      if (standardFilter) params.standard = standardFilter;
      const res: any = await accountingApi.accounts(params);
      const results: AccountRow[] = res.data?.results || [];
      setRows(results);
      setExpandedKeys(results.filter((row) => row.is_summary).map((row) => row.id));
    } catch {
      message.error('获取会计科目失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRows();
  }, [typeFilter, standardFilter]);

  const tree = useMemo(() => buildTree(rows), [rows]);

  const parentOptions = rows
    .filter((row) => row.account_type === accountType
      && row.standard === formStandard
      && row.id !== editing?.id)
    .map((row) => ({ label: `${row.code} ${row.name}`, value: row.id }));

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      standard: 'cas2024',
      account_type: 'asset',
      is_summary: false,
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (record: AccountRow) => {
    setEditing(record);
    form.setFieldsValue(record);
    setModalOpen(true);
  };

  const handleSubmit = async (values: any) => {
    try {
      if (editing) {
        await accountingApi.updateAccount(editing.id, values);
        message.success('科目已更新');
      } else {
        await accountingApi.createAccount(values);
        message.success('科目已创建');
      }
      setModalOpen(false);
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '保存失败');
    }
  };

  const handleDelete = async (record: AccountRow) => {
    try {
      await accountingApi.deleteAccount(record.id);
      message.success('科目已删除');
      fetchRows();
    } catch (e: any) {
      message.error(e.message || '删除失败');
    }
  };

  const columns = [
    { title: '科目编码', dataIndex: 'code', key: 'code', width: 140 },
    { title: '科目名称', dataIndex: 'name', key: 'name' },
    {
      title: '准则',
      dataIndex: 'standard_display',
      key: 'standard_display',
      width: 170,
      render: (v: string, record: AccountRow) => (
        <Tag color={record.standard === 'small_business' ? 'cyan' : 'geekblue'}>{v}</Tag>
      ),
    },
    {
      title: '类别',
      dataIndex: 'account_type_display',
      key: 'account_type_display',
      width: 110,
      render: (v: string) => <Tag>{v}</Tag>,
    },
    {
      title: '方向',
      dataIndex: 'direction_display',
      key: 'direction_display',
      width: 80,
    },
    {
      title: '类型',
      dataIndex: 'is_summary',
      key: 'is_summary',
      width: 90,
      render: (v: boolean) => (v ? <Tag color="gold">汇总</Tag> : <Tag color="blue">明细</Tag>),
    },
    {
      title: '状态',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 80,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag color="red">停用</Tag>),
    },
    {
      title: '操作',
      key: 'action',
      width: 180,
      render: (_: any, record: AccountRow) => (
        <Space>
          <Permission required="accounting:account:update">
            <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
          </Permission>
          <Permission required="accounting:account:delete">
            <Popconfirm title="确认删除该科目？" onConfirm={() => handleDelete(record)}>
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
        <h2 style={{ margin: 0 }}>科目表</h2>
        <Space>
          <Input.Search
            placeholder="编码/名称"
            allowClear
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            onSearch={fetchRows}
            style={{ width: 200 }}
          />
          <Select
            placeholder="全部类别"
            allowClear
            options={ACCOUNT_TYPES}
            value={typeFilter}
            onChange={setTypeFilter}
            style={{ width: 140 }}
          />
          <Select
            placeholder="全部准则"
            allowClear
            options={STANDARDS}
            value={standardFilter}
            onChange={setStandardFilter}
            style={{ width: 190 }}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchRows}>刷新</Button>
          <Permission required="accounting:account:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新建科目</Button>
          </Permission>
        </Space>
      </div>

      <Card>
        <Table
          rowKey="id"
          columns={columns}
          dataSource={tree}
          loading={loading}
          pagination={false}
          expandable={{ expandedRowKeys: expandedKeys, onExpandedRowsChange: (keys) => setExpandedKeys([...keys]) }}
        />
      </Card>

      <Modal
        title={editing ? '编辑科目' : '新建科目'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item name="standard" label="会计准则" rules={[{ required: true }]}>
            <Select
              options={STANDARDS}
              onChange={() => form.setFieldsValue({ parent: undefined })}
            />
          </Form.Item>
          <Form.Item name="code" label="科目编码" rules={[{ required: true, message: '请输入科目编码' }]}>
            <Input placeholder="如 1001" />
          </Form.Item>
          <Form.Item name="name" label="科目名称" rules={[{ required: true, message: '请输入科目名称' }]}>
            <Input placeholder="如 库存现金" />
          </Form.Item>
          <Form.Item name="account_type" label="科目类别" rules={[{ required: true }]}>
            <Select
              options={ACCOUNT_TYPES}
              onChange={() => form.setFieldsValue({ parent: undefined })}
            />
          </Form.Item>
          <Form.Item name="parent" label="上级科目" extra="上级科目须与当前科目同准则、同类别">
            <Select allowClear showSearch optionFilterProp="label" options={parentOptions} placeholder="顶级科目" />
          </Form.Item>
          <Form.Item name="is_summary" label="汇总科目" valuePropName="checked" extra="汇总科目不能直接记账或作为默认科目">
            <Switch />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" htmlType="submit">保存</Button>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default AccountManagement;
