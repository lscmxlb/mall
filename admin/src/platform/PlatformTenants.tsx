import React, { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Dropdown,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Tag,
  message,
} from 'antd';
import type { MenuProps } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import {
  consoleApi,
  hasConsolePermission,
  type TenantBrief,
  type TenantModuleInfo,
} from '../services/consoleApi';

const STATUS_COLORS: Record<string, string> = {
  active: 'green',
  provisioning: 'blue',
  suspended: 'orange',
  archived: 'red',
};

const statusActions = (record: TenantBrief): MenuProps['items'] => {
  const items: MenuProps['items'] = [];
  if (record.status === 'active') {
    items.push({ key: 'suspended', label: '停服' });
    items.push({ key: 'archived', label: '归档' });
  } else if (record.status === 'suspended') {
    items.push({ key: 'active', label: '恢复正常' });
    items.push({ key: 'archived', label: '归档' });
  } else if (record.status === 'archived') {
    items.push({ key: 'active', label: '恢复正常' });
  } else {
    items.push({ key: 'active', label: '置为正常' });
  }
  return items;
};

const PlatformTenants: React.FC = () => {
  const [list, setList] = useState<TenantBrief[]>([]);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [statusFilter, setStatusFilter] = useState<string | undefined>();

  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createForm] = Form.useForm();

  const [modulesFor, setModulesFor] = useState<TenantBrief | null>(null);
  const [moduleRows, setModuleRows] = useState<TenantModuleInfo[]>([]);
  const [modulesLoading, setModulesLoading] = useState(false);

  const [wechatFor, setWechatFor] = useState<TenantBrief | null>(null);
  const [wechatSaving, setWechatSaving] = useState(false);
  const [wechatForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await consoleApi.tenants({ q: keyword || undefined, status: statusFilter });
      setList(payload.results || []);
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setLoading(false);
    }
  }, [keyword, statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const handleStatus = async (code: string, status: string) => {
    try {
      await consoleApi.setTenantStatus(code, status);
      message.success('状态已更新');
      load();
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const handleCreate = async () => {
    const values = await createForm.validateFields();
    setCreating(true);
    try {
      const payload = await consoleApi.createTenant(values);
      setCreateOpen(false);
      createForm.resetFields();
      Modal.success({
        title: '租户开通成功',
        width: 520,
        content: (
          <ul style={{ paddingLeft: 20, marginBottom: 0 }}>
            {payload.notes.map((note, index) => (
              <li key={index}>{note}</li>
            ))}
          </ul>
        ),
      });
      load();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setCreating(false);
    }
  };

  const openModules = async (tenant: TenantBrief) => {
    setModulesFor(tenant);
    setModulesLoading(true);
    try {
      const payload = await consoleApi.tenantModules(tenant.code);
      setModuleRows(payload.results || []);
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setModulesLoading(false);
    }
  };

  const handleToggleModule = async (module: TenantModuleInfo, enabled: boolean) => {
    if (!modulesFor) return;
    try {
      await consoleApi.toggleTenantModule(modulesFor.code, module.code, enabled);
      setModuleRows((rows) =>
        rows.map((row) => (row.code === module.code ? { ...row, enabled, source: 'override' } : row)),
      );
      message.success(`模块“${module.name}”已${enabled ? '开启' : '关闭'}`);
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const openWechat = (tenant: TenantBrief) => {
    setWechatFor(tenant);
  };

  const handleSaveWechat = async () => {
    if (!wechatFor) return;
    const values = await wechatForm.validateFields();
    setWechatSaving(true);
    try {
      await consoleApi.tenantSetWechat(wechatFor.code, {
        wx_appid: values.wx_appid || '',
        wx_secret: values.wx_secret || '',
        clear_secret: !!values.clear_secret,
      });
      message.success('小程序配置已保存');
      setWechatFor(null);
      load();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setWechatSaving(false);
    }
  };

  const columns: ColumnsType<TenantBrief> = [
    { title: '编码', dataIndex: 'code', width: 110 },
    { title: '名称', dataIndex: 'name', width: 160 },
    {
      title: '状态',
      dataIndex: 'status_label',
      width: 90,
      render: (label: string, record) => <Tag color={STATUS_COLORS[record.status]}>{label}</Tag>,
    },
    {
      title: '域名',
      dataIndex: 'domains',
      render: (domains: string[]) =>
        domains.length ? domains.map((domain) => <Tag key={domain}>{domain}</Tag>) : '-',
    },
    { title: '数据库', dataIndex: 'db_name', width: 210 },
    {
      title: '模块覆盖',
      dataIndex: 'module_overrides',
      width: 90,
      render: (count: number, record) => (
        <Button type="link" size="small" onClick={() => openModules(record)}>
          {count || 0} 项覆盖
        </Button>
      ),
    },
    { title: '创建时间', dataIndex: 'created_at', width: 165 },
    {
      title: '小程序',
      key: 'wechat',
      width: 110,
      render: (_, record) =>
        record.has_wx_secret ? (
          <Tag color="green">已配置</Tag>
        ) : (
          <Tag>未配置</Tag>
        ),
    },
    {
      title: '操作',
      key: 'actions',
      width: 180,
      render: (_, record) => (
        <Space size={0}>
          <Dropdown
            menu={{
              items: statusActions(record),
              onClick: ({ key }) => handleStatus(record.code, key),
            }}
          >
            <Button type="link" size="small">
              状态管理
            </Button>
          </Dropdown>
          <Button type="link" size="small" onClick={() => openWechat(record)}>
            小程序配置
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <Card
      title="租户管理"
      extra={
        <Space>
          <Input.Search
            placeholder="编码 / 名称"
            allowClear
            style={{ width: 200 }}
            onSearch={(value) => setKeyword(value.trim())}
          />
          <Select
            placeholder="状态筛选"
            allowClear
            style={{ width: 120 }}
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: 'active', label: '正常' },
              { value: 'provisioning', label: '开通中' },
              { value: 'suspended', label: '停服' },
              { value: 'archived', label: '归档' },
            ]}
          />
          <Button icon={<ReloadOutlined />} onClick={load}>
            刷新
          </Button>
          {hasConsolePermission('platform:tenant:create') && (
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
              开通租户
            </Button>
          )}
        </Space>
      }
    >
      <Table rowKey="code" size="middle" loading={loading} columns={columns} dataSource={list} />

      <Modal
        title="开通租户"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={handleCreate}
        okText="开通"
        confirmLoading={creating}
        destroyOnClose
      >
        <Form form={createForm} layout="vertical" preserve={false}>
          <Form.Item
            name="code"
            label="租户编码"
            rules={[
              { required: true, message: '请输入租户编码' },
              {
                pattern: /^[a-z][a-z0-9_]{1,48}$/,
                message: '小写字母开头，仅含字母/数字/下划线，2-49 位',
              },
            ]}
          >
            <Input placeholder="如 globex" />
          </Form.Item>
          <Form.Item name="name" label="租户名称">
            <Input placeholder="默认与编码相同" />
          </Form.Item>
          <Form.Item name="domain" label="绑定域名">
            <Input placeholder="如 globex.example.com（可留空）" />
          </Form.Item>
          <Form.Item name="admin_username" label="管理员账号">
            <Input placeholder="默认 {编码}_admin" />
          </Form.Item>
          <Form.Item name="admin_password" label="管理员密码">
            <Input.Password placeholder="留空自动生成（开通结果中展示）" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={modulesFor ? `模块配置 · ${modulesFor.name}（${modulesFor.code}）` : '模块配置'}
        open={!!modulesFor}
        onCancel={() => setModulesFor(null)}
        footer={null}
        destroyOnClose
      >
        <Table
          rowKey="code"
          size="small"
          loading={modulesLoading}
          pagination={false}
          dataSource={moduleRows}
          columns={[
            { title: '模块', dataIndex: 'name', width: 140 },
            { title: '编码', dataIndex: 'code', width: 100 },
            {
              title: '来源',
              dataIndex: 'source',
              width: 80,
              render: (source: string) =>
                source === 'override' ? <Tag color="blue">租户覆盖</Tag> : <Tag>默认值</Tag>,
            },
            {
              title: '开关',
              key: 'enabled',
              render: (_, record) => (
                <Popconfirm
                  title={`确认${record.enabled ? '关闭' : '开启'}模块“${record.name}”？`}
                  description="开关即时生效，影响该租户前台与后台菜单。"
                  onConfirm={() => handleToggleModule(record, !record.enabled)}
                >
                  <Switch
                    checked={record.enabled}
                    disabled={!hasConsolePermission('platform:module:update')}
                  />
                </Popconfirm>
              ),
            },
          ]}
        />
      </Modal>

      <Modal
        title={wechatFor ? `小程序配置 · ${wechatFor.name}（${wechatFor.code}）` : '小程序配置'}
        open={!!wechatFor}
        onCancel={() => setWechatFor(null)}
        onOk={handleSaveWechat}
        okText="保存"
        confirmLoading={wechatSaving}
        destroyOnClose
      >
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="凭证加密存储于控制平面；单独发布该租户小程序时构建注入 AppID。"
          description="本地开发（DEBUG）未配置时走模拟登录；生产环境未配置将拒绝微信登录。"
        />
        <Form
          form={wechatForm}
          layout="vertical"
          preserve={false}
          initialValues={{
            wx_appid: wechatFor?.wx_appid || '',
            wx_secret: '',
            clear_secret: false,
          }}
        >
          <Form.Item
            name="wx_appid"
            label="小程序 AppID"
            extra="留空表示不启用微信登录（该租户小程序不可用）"
          >
            <Input placeholder="wx 开头的微信小程序 AppID" allowClear />
          </Form.Item>
          <Form.Item
            name="wx_secret"
            label={
              wechatFor?.has_wx_secret ? '小程序 Secret（当前已配置）' : '小程序 Secret'
            }
            extra="Secret 只写不读；留空表示保持不变"
          >
            <Input.Password placeholder="留空保持不变" autoComplete="new-password" />
          </Form.Item>
          <Form.Item
            name="clear_secret"
            valuePropName="checked"
            extra="勾选后保存将清空已存 Secret（调试用）"
          >
            <Checkbox disabled={!wechatFor?.has_wx_secret}>清空已保存的 Secret</Checkbox>
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
};

export default PlatformTenants;
