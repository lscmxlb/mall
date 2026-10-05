import React, { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Divider,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { ReloadOutlined } from '@ant-design/icons';
import {
  consoleApi,
  type PluginDetailPayload,
  type PluginInfo,
  type PluginSchemaField,
  type TenantBrief,
  type TenantPluginInfo,
} from '../services/consoleApi';

const MODE_LABELS: Record<string, string> = {
  platform_provider: '平台服务商',
  tenant_own: '租户自有',
};

const STATUS_COLORS: Record<string, string> = {
  none: 'default',
  applied: 'orange',
  approved: 'blue',
  enabled: 'green',
  disabled: 'default',
  rejected: 'red',
};

const schemaFields = (schema?: { fields?: PluginSchemaField[] }): PluginSchemaField[] => schema?.fields || [];

const fieldsForMode = (fields: PluginSchemaField[], mode: string): PluginSchemaField[] =>
  fields.filter((field) => !field.modes || field.modes.includes(mode));

const buildConfig = (
  fields: PluginSchemaField[],
  values: Record<string, unknown>,
  clearKeys: string[],
): Record<string, string> => {
  const config: Record<string, string> = {};
  fields.forEach((field) => {
    const value = values[field.key];
    if (field.secret) {
      if (typeof value === 'string' && value) config[field.key] = value;
    } else {
      config[field.key] = typeof value === 'string' ? value : '';
    }
  });
  clearKeys.forEach((key) => delete config[key]);
  return config;
};

const PlatformPlugins: React.FC = () => {
  const [list, setList] = useState<PluginInfo[]>([]);
  const [loading, setLoading] = useState(false);

  // 平台凭证弹窗
  const [platformDetail, setPlatformDetail] = useState<PluginDetailPayload | null>(null);
  const [platformOpen, setPlatformOpen] = useState(false);
  const [platformSaving, setPlatformSaving] = useState(false);
  const [platformClear, setPlatformClear] = useState<string[]>([]);
  const [platformForm] = Form.useForm();

  // 租户开通弹窗
  const [tenantPlugin, setTenantPlugin] = useState<PluginInfo | null>(null);
  const [tenantOpen, setTenantOpen] = useState(false);
  const [tenantOptions, setTenantOptions] = useState<TenantBrief[]>([]);
  const [tenantCode, setTenantCode] = useState('');
  const [tenantEntry, setTenantEntry] = useState<TenantPluginInfo | null>(null);
  const [tenantLoading, setTenantLoading] = useState(false);
  const [tenantMode, setTenantMode] = useState('');
  const [tenantBusy, setTenantBusy] = useState(false);
  const [tenantSchema, setTenantSchema] = useState<PluginSchemaField[]>([]);
  const [tenantSecretKeys, setTenantSecretKeys] = useState<string[]>([]);
  const [tenantClear, setTenantClear] = useState<string[]>([]);
  const [tenantForm] = Form.useForm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const payload = await consoleApi.servicePlugins();
      setList(payload.results || []);
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!platformOpen || !platformDetail) return;
    const init: Record<string, string> = {};
    schemaFields(platformDetail.plugin.platform_config_schema).forEach((field) => {
      init[field.key] = field.secret ? '' : platformDetail.platform_config[field.key] || '';
    });
    platformForm.setFieldsValue(init);
    setPlatformClear([]);
  }, [platformOpen, platformDetail, platformForm]);

  const loadTenantEntry = useCallback(
    async (pluginCode: string, code: string) => {
      setTenantLoading(true);
      try {
        const payload = await consoleApi.tenantServicePlugins(code);
        const entry = (payload.results || []).find((item) => item.code === pluginCode) || null;
        setTenantEntry(entry);
        if (entry) setTenantMode(entry.credential_mode || entry.credential_modes[0] || '');
      } catch (err: any) {
        message.error(err.message);
      } finally {
        setTenantLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    if (tenantOpen && tenantPlugin && tenantCode) {
      loadTenantEntry(tenantPlugin.code, tenantCode);
    }
  }, [tenantOpen, tenantPlugin, tenantCode, loadTenantEntry]);

  useEffect(() => {
    if (!tenantEntry) {
      tenantForm.resetFields();
      setTenantClear([]);
      return;
    }
    const init: Record<string, string> = {};
    fieldsForMode(tenantSchema, tenantEntry.credential_mode).forEach((field) => {
      init[field.key] = field.secret ? '' : tenantEntry.config[field.key] || '';
    });
    tenantForm.setFieldsValue(init);
    setTenantClear([]);
  }, [tenantEntry, tenantSchema, tenantForm]);

  const openPlatform = async (plugin: PluginInfo) => {
    setPlatformOpen(true);
    setPlatformDetail(null);
    try {
      setPlatformDetail(await consoleApi.servicePluginDetail(plugin.code));
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const openTenant = async (plugin: PluginInfo) => {
    setTenantPlugin(plugin);
    setTenantEntry(null);
    setTenantOpen(true);
    try {
      const detail = await consoleApi.servicePluginDetail(plugin.code);
      setTenantSchema(schemaFields(detail.plugin.config_schema));
      setTenantSecretKeys(detail.plugin.secret_keys || []);
      const payload = await consoleApi.tenants();
      setTenantOptions(payload.results || []);
      if (!tenantCode && payload.results?.length) setTenantCode(payload.results[0].code);
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const togglePlatformClear = (key: string, checked: boolean) => {
    setPlatformClear((prev) => (checked ? [...prev, key] : prev.filter((item) => item !== key)));
    if (checked) platformForm.setFieldValue(key, '');
  };

  const toggleTenantClear = (key: string, checked: boolean) => {
    setTenantClear((prev) => (checked ? [...prev, key] : prev.filter((item) => item !== key)));
    if (checked) tenantForm.setFieldValue(key, '');
  };

  const savePlatform = async () => {
    if (!platformDetail) return;
    const fields = schemaFields(platformDetail.plugin.platform_config_schema);
    const values = await platformForm.validateFields();
    const config = buildConfig(fields, values, platformClear);
    setPlatformSaving(true);
    try {
      await consoleApi.setPluginPlatformConfig(platformDetail.plugin.code, {
        config,
        clear_secrets: platformClear,
      });
      message.success('平台凭证已保存');
      setPlatformDetail(await consoleApi.servicePluginDetail(platformDetail.plugin.code));
      load();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setPlatformSaving(false);
    }
  };

  const saveTenantConfig = async () => {
    if (!tenantPlugin || !tenantEntry) return;
    const values = await tenantForm.validateFields();
    const config = buildConfig(visibleTenantFields, values, tenantClear);
    try {
      await consoleApi.setTenantPluginConfig(tenantCode, {
        plugin: tenantPlugin.code,
        config,
        clear_secrets: tenantClear,
      });
      message.success('租户配置已保存');
      loadTenantEntry(tenantPlugin.code, tenantCode);
    } catch (err: any) {
      message.error(err.message);
    }
  };

  const runAction = async (action: string) => {
    if (!tenantPlugin) return;
    setTenantBusy(true);
    try {
      await consoleApi.tenantPluginAction(tenantCode, {
        plugin: tenantPlugin.code,
        action,
        credential_mode: action === 'apply' ? tenantMode || undefined : undefined,
      });
      message.success('操作成功');
      loadTenantEntry(tenantPlugin.code, tenantCode);
      load();
    } catch (err: any) {
      message.error(err.message);
    } finally {
      setTenantBusy(false);
    }
  };

  const columns: ColumnsType<PluginInfo> = [
    { title: '排序', dataIndex: 'sort', width: 70 },
    {
      title: '插件',
      dataIndex: 'name',
      render: (value: string, record) => (
        <Space>
          <span>{value}</span>
          <Tag>{record.category_label}</Tag>
        </Space>
      ),
    },
    { title: '编码', dataIndex: 'code', width: 130 },
    {
      title: '凭证模式',
      dataIndex: 'credential_modes',
      width: 180,
      render: (modes: string[]) => (
        <>
          {(modes || []).map((mode) => (
            <Tag key={mode}>{MODE_LABELS[mode] || mode}</Tag>
          ))}
        </>
      ),
    },
    {
      title: '租户启用',
      dataIndex: 'tenant_stats',
      width: 110,
      render: (stats: PluginInfo['tenant_stats']) => (
        <span>
          {stats?.enabled || 0} / {stats?.total || 0}
        </span>
      ),
    },
    {
      title: '适配器',
      dataIndex: 'adapter_registered',
      width: 110,
      render: (registered: boolean) =>
        registered ? <Tag color="green">已接入</Tag> : <Tag color="orange">待接入</Tag>,
    },
    {
      title: '操作',
      key: 'actions',
      width: 200,
      render: (_, record) => (
        <Space>
          <Button size="small" onClick={() => openPlatform(record)}>
            平台凭证
          </Button>
          <Button size="small" type="primary" onClick={() => openTenant(record)}>
            租户开通
          </Button>
        </Space>
      ),
    },
  ];

  const platformFields = schemaFields(platformDetail?.plugin.platform_config_schema);
  const visibleTenantFields = tenantEntry ? fieldsForMode(tenantSchema, tenantEntry.credential_mode) : [];

  const renderStatusActions = () => {
    if (!tenantEntry) return null;
    const status = tenantEntry.status;
    if (status === 'none' || status === 'rejected') {
      return (
        <Space>
          {tenantEntry.credential_modes.length > 1 && (
            <Select
              size="small"
              style={{ width: 130 }}
              value={tenantMode}
              onChange={setTenantMode}
              options={tenantEntry.credential_modes.map((mode) => ({
                value: mode,
                label: MODE_LABELS[mode] || mode,
              }))}
            />
          )}
          <Button size="small" type="primary" loading={tenantBusy} onClick={() => runAction('apply')}>
            {status === 'rejected' ? '重新申请' : '申请开通'}
          </Button>
        </Space>
      );
    }
    if (status === 'applied') {
      return (
        <Space>
          <Button size="small" type="primary" loading={tenantBusy} onClick={() => runAction('approve')}>
            通过
          </Button>
          <Button size="small" danger loading={tenantBusy} onClick={() => runAction('reject')}>
            驳回
          </Button>
        </Space>
      );
    }
    if (status === 'approved' || status === 'disabled') {
      return (
        <Button size="small" type="primary" loading={tenantBusy} onClick={() => runAction('enable')}>
          启用
        </Button>
      );
    }
    if (status === 'enabled') {
      return (
        <Button size="small" danger loading={tenantBusy} onClick={() => runAction('disable')}>
          停用
        </Button>
      );
    }
    return null;
  };

  return (
    <Card
      title="插件管理"
      extra={
        <Button icon={<ReloadOutlined />} onClick={load}>
          刷新
        </Button>
      }
    >
      <p style={{ color: '#8c8c8c', marginTop: 0 }}>
        插件为平台注册的外部服务能力（支付/短信/存储/电子签）。平台侧凭证用于服务商模式；租户开通后配置租户侧参数并启用，
        启用后回调经「回调地址 /api/service-plugins/callback/插件编码/」按租户域名路由并全程留痕。
      </p>
      <Table rowKey="code" size="middle" loading={loading} columns={columns} dataSource={list} />

      <Modal
        title={`平台凭证 · ${platformDetail?.plugin.name || ''}`}
        open={platformOpen}
        onCancel={() => setPlatformOpen(false)}
        onOk={savePlatform}
        okText="保存"
        confirmLoading={platformSaving}
        okButtonProps={{ disabled: platformFields.length === 0 }}
        destroyOnClose
      >
        {platformDetail && platformFields.length === 0 && (
          <Alert type="info" showIcon message="该插件无平台侧凭证（租户自有模式）。" />
        )}
        {platformFields.length > 0 && (
          <Form form={platformForm} layout="vertical">
            <p style={{ color: '#8c8c8c' }}>
              平台侧凭证（服务商模式）为全平台共用；密钥类字段回显为掩码，留空保持不变，勾选「清空」则删除已存值。
            </p>
            {platformFields.map((field) => (
              <Form.Item
                key={field.key}
                name={field.key}
                label={field.label}
                rules={field.required && !platformClear.includes(field.key)
                  ? [{ required: true, message: `请填写${field.label}` }]
                  : undefined}
                extra={
                  field.secret ? (
                    <Checkbox
                      checked={platformClear.includes(field.key)}
                      onChange={(event) => togglePlatformClear(field.key, event.target.checked)}
                    >
                      清空已存值
                    </Checkbox>
                  ) : undefined
                }
              >
                {field.secret ? (
                  <Input.Password
                    disabled={platformClear.includes(field.key)}
                    placeholder={
                      platformDetail.platform_config[field.key] ? '已配置：******（留空保持不变）' : '未配置'
                    }
                  />
                ) : (
                  <Input placeholder={field.required ? '必填' : '可选'} />
                )}
              </Form.Item>
            ))}
            <div style={{ color: '#8c8c8c' }}>
              平台凭证状态：{platformDetail.platform_config_ready ? '已就绪' : '未就绪'}
            </div>
          </Form>
        )}
      </Modal>

      <Modal
        title={`租户开通 · ${tenantPlugin?.name || ''}`}
        open={tenantOpen}
        onCancel={() => setTenantOpen(false)}
        footer={null}
        width={620}
        destroyOnClose
      >
        <Space style={{ marginBottom: 12 }}>
          <span>租户：</span>
          <Select
            style={{ width: 220 }}
            value={tenantCode || undefined}
            onChange={setTenantCode}
            placeholder="选择租户"
            loading={tenantLoading}
            options={tenantOptions.map((tenant) => ({
              value: tenant.code,
              label: `${tenant.name}（${tenant.code}）`,
            }))}
          />
          {tenantEntry && (
            <>
              <Tag color={STATUS_COLORS[tenantEntry.status] || 'default'}>{tenantEntry.status_label}</Tag>
              {tenantEntry.status !== 'none' && (
                <Tag color={tenantEntry.config_ready ? 'green' : 'orange'}>
                  {tenantEntry.config_ready ? '配置已就绪' : '配置未完成'}
                </Tag>
              )}
            </>
          )}
        </Space>
        <div style={{ marginBottom: 12 }}>{renderStatusActions()}</div>
        {tenantEntry && tenantEntry.missing_config_keys.length > 0 && (
          <Alert
            type="warning"
            showIcon
            style={{ marginBottom: 12 }}
            message={`缺少配置：${tenantEntry.missing_config_keys.join('、')}`}
          />
        )}
        {tenantEntry && tenantEntry.status !== 'none' && visibleTenantFields.length > 0 && (
          <>
            <Divider plain>租户配置</Divider>
            <Form form={tenantForm} layout="vertical">
              {visibleTenantFields.map((field) => (
                <Form.Item
                  key={field.key}
                  name={field.key}
                  label={field.label}
                  rules={field.required && !tenantClear.includes(field.key)
                    ? [{ required: true, message: `请填写${field.label}` }]
                    : undefined}
                  extra={
                    field.secret ? (
                      <Checkbox
                        checked={tenantClear.includes(field.key)}
                        onChange={(event) => toggleTenantClear(field.key, event.target.checked)}
                      >
                        清空已存值
                      </Checkbox>
                    ) : undefined
                  }
                >
                  {field.secret ? (
                    <Input.Password
                      disabled={tenantClear.includes(field.key)}
                      placeholder={tenantEntry.config[field.key] ? '已配置：******（留空保持不变）' : '未配置'}
                    />
                  ) : (
                    <Input placeholder={field.required ? '必填' : '可选'} />
                  )}
                </Form.Item>
              ))}
            </Form>
            <Button type="primary" onClick={saveTenantConfig}>
              保存配置
            </Button>
          </>
        )}
      </Modal>
    </Card>
  );
};

export default PlatformPlugins;
