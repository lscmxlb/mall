import React, { useEffect, useMemo, useState } from 'react';
import {
  Alert, Button, Card, Col, Empty, Form, Input, Modal, Popconfirm, Row, Segmented, Space, Tag, Tooltip,
  message,
} from 'antd';
import {
  ApiOutlined, CloudServerOutlined, CreditCardOutlined, MessageOutlined, ReloadOutlined, SafetyOutlined,
  ShopOutlined, ThunderboltOutlined,
} from '@ant-design/icons';
import { pluginMarketApi } from '../../services/api';
import { useI18n } from '../../i18n';

interface ConfigField {
  key: string;
  label: string;
  required?: boolean;
  secret?: boolean;
  modes?: string[];
}

interface MarketplacePlugin {
  code: string;
  name: string;
  category: string;
  category_label: string;
  description: string;
  credential_modes: string[];
  credential_mode: string;
  adapter_registered: boolean;
  status: 'none' | 'applied' | 'approved' | 'enabled' | 'disabled' | 'rejected';
  status_label: string;
  config: Record<string, any>;
  config_schema: { fields: ConfigField[] };
  config_ready: boolean;
  platform_config_ready: boolean;
  missing_config_keys: string[];
  apply_note: string;
  review_note: string;
  can_apply: boolean;
  can_config: boolean;
  can_enable: boolean;
  can_disable: boolean;
}

const STATUS_META: Record<string, { color: string; text: string }> = {
  none: { color: 'default', text: '未开通' },
  applied: { color: 'processing', text: '待平台审核' },
  approved: { color: 'blue', text: '已通过' },
  enabled: { color: 'success', text: '已启用' },
  disabled: { color: 'warning', text: '已停用' },
  rejected: { color: 'error', text: '已驳回' },
};

const CATEGORY_OPTIONS = [
  { label: '全部', value: 'all' },
  { label: '支付', value: 'payment' },
  { label: '短信', value: 'sms' },
  { label: '存储', value: 'storage' },
  { label: '电子签', value: 'sign' },
  { label: '渠道', value: 'channel' },
  { label: '其他', value: 'other' },
];

const CATEGORY_ICON: Record<string, React.ReactNode> = {
  payment: <CreditCardOutlined />,
  sms: <MessageOutlined />,
  storage: <CloudServerOutlined />,
  sign: <SafetyOutlined />,
  channel: <ShopOutlined />,
  other: <ApiOutlined />,
};

const MODE_LABEL: Record<string, string> = {
  platform_provider: '平台服务商',
  tenant_own: '租户自有凭证',
};

const PluginMarket: React.FC = () => {
  const { t } = useI18n();
  const [data, setData] = useState<MarketplacePlugin[]>([]);
  const [loading, setLoading] = useState(false);
  const [category, setCategory] = useState('all');

  const [applyTarget, setApplyTarget] = useState<MarketplacePlugin | null>(null);
  const [applying, setApplying] = useState(false);
  const [applyForm] = Form.useForm();

  const [configTarget, setConfigTarget] = useState<MarketplacePlugin | null>(null);
  const [savingConfig, setSavingConfig] = useState(false);
  const [configForm] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await pluginMarketApi.list();
      setData(res.data?.results || []);
    } catch (err: any) {
      message.error(err?.message || '获取插件市场失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const visible = useMemo(
    () => (category === 'all' ? data : data.filter((item) => item.category === category)),
    [data, category],
  );

  const stats = useMemo(() => ({
    total: data.length,
    applied: data.filter((item) => item.status === 'applied').length,
    enabled: data.filter((item) => item.status === 'enabled').length,
  }), [data]);

  const openApply = (plugin: MarketplacePlugin) => {
    setApplyTarget(plugin);
    applyForm.setFieldsValue({
      credential_mode: plugin.credential_mode || plugin.credential_modes[0],
      note: '',
    });
  };

  const handleApply = async (values: any) => {
    if (!applyTarget) return;
    setApplying(true);
    try {
      await pluginMarketApi.apply(applyTarget.code, values);
      message.success('申请已提交，等待平台审核');
      setApplyTarget(null);
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '申请失败');
    } finally {
      setApplying(false);
    }
  };

  const openConfig = (plugin: MarketplacePlugin) => {
    setConfigTarget(plugin);
    const initials: Record<string, any> = {};
    (plugin.config_schema.fields || []).forEach((field) => {
      initials[field.key] = plugin.config?.[field.key] ?? '';
    });
    configForm.setFieldsValue(initials);
  };

  const handleSaveConfig = async (values: any) => {
    if (!configTarget) return;
    setSavingConfig(true);
    try {
      await pluginMarketApi.saveConfig(configTarget.code, values);
      message.success('配置已保存');
      setConfigTarget(null);
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '保存配置失败');
    } finally {
      setSavingConfig(false);
    }
  };

  const handleToggle = async (plugin: MarketplacePlugin, enabled: boolean) => {
    try {
      await pluginMarketApi.toggle(plugin.code, enabled);
      message.success(enabled ? '插件已启用' : '插件已停用');
      fetchData();
    } catch (err: any) {
      message.error(err?.message || (enabled ? '启用失败' : '停用失败'));
    }
  };

  const renderActions = (plugin: MarketplacePlugin) => {
    const actions: React.ReactNode[] = [];
    if (plugin.can_apply) {
      actions.push(
        <Button key="apply" type="primary" icon={<ThunderboltOutlined />} onClick={() => openApply(plugin)}>
          {t('申请开通')}
        </Button>,
      );
    }
    if (plugin.can_config) {
      actions.push(
        <Button key="config" onClick={() => openConfig(plugin)}>
          {t('配置凭证')}
        </Button>,
      );
    }
    if (plugin.can_enable) {
      actions.push(
        <Button key="enable" type="primary" ghost onClick={() => handleToggle(plugin, true)}>
          启用
        </Button>,
      );
    }
    if (plugin.can_disable) {
      actions.push(
        <Popconfirm
          key="disable"
          title="停用后将无法调用该插件能力，确认停用？"
          onConfirm={() => handleToggle(plugin, false)}
        >
          <Button danger>停用</Button>
        </Popconfirm>,
      );
    }
    if (plugin.status === 'applied') {
      actions.push(
        <Tooltip key="waiting" title="平台审核通过后才能启用">
          <Button disabled>等待平台审核</Button>
        </Tooltip>,
      );
    }
    if (plugin.status === 'rejected') {
      actions.push(<Tag key="rejected" color="error">{t('申请被驳回：{note}', { note: plugin.review_note || t('请联系平台') })}</Tag>);
    }
    return actions;
  };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>插件市场</h2>
        <Button icon={<ReloadOutlined />} loading={loading} onClick={fetchData}>
          刷新
        </Button>
      </div>

      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="插件由平台统一提供。提交开通申请后需平台审核通过，再配置租户侧凭证即可启用；密钥类配置加密存储且不回显明文。"
      />

      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={8}>
          <Card size="small"><span style={{ color: '#888' }}>可用插件</span><div style={{ fontSize: 24, fontWeight: 600 }}>{stats.total}</div></Card>
        </Col>
        <Col span={8}>
          <Card size="small"><span style={{ color: '#888' }}>待平台审核</span><div style={{ fontSize: 24, fontWeight: 600 }}>{stats.applied}</div></Card>
        </Col>
        <Col span={8}>
          <Card size="small"><span style={{ color: '#888' }}>已启用</span><div style={{ fontSize: 24, fontWeight: 600 }}>{stats.enabled}</div></Card>
        </Col>
      </Row>

      <Segmented
        options={CATEGORY_OPTIONS}
        value={category}
        onChange={(value) => setCategory(String(value))}
        style={{ marginBottom: 16 }}
      />

      {visible.length === 0 ? (
        <Empty description="该分类下暂无可用插件" />
      ) : (
        <Row gutter={[16, 16]}>
          {visible.map((plugin) => {
            const meta = STATUS_META[plugin.status] || STATUS_META.none;
            return (
              <Col xs={24} md={12} xl={8} key={plugin.code}>
                <Card
                  loading={loading}
                  title={
                    <Space>
                      <span style={{ color: '#1677ff', fontSize: 18 }}>{CATEGORY_ICON[plugin.category]}</span>
                      <span>{plugin.name}</span>
                      <Tag>{plugin.category_label}</Tag>
                    </Space>
                  }
                  extra={<Tag color={meta.color}>{meta.text}</Tag>}
                  style={{ height: '100%' }}
                  actions={renderActions(plugin)}
                >
                  <div style={{ minHeight: 92 }}>
                    <div style={{ color: '#666', lineHeight: 1.7 }}>{plugin.description}</div>
                    <div style={{ marginTop: 10 }}>
                      <Space size={[4, 8]} wrap>
                        <Tag color={plugin.adapter_registered ? 'green' : 'default'}>
                          {plugin.adapter_registered ? '适配器已接入' : '适配器未接入'}
                        </Tag>
                        {plugin.credential_mode && <Tag>{t('凭证：{mode}', { mode: t(MODE_LABEL[plugin.credential_mode] || plugin.credential_mode) })}</Tag>}
                        {plugin.status !== 'none' && (
                          <Tag color={plugin.config_ready ? 'green' : 'orange'}>
                            {plugin.config_ready ? '配置就绪' : '配置未完成'}
                          </Tag>
                        )}
                        {plugin.credential_mode === 'platform_provider' && (
                          <Tag color={plugin.platform_config_ready ? 'green' : 'red'}>
                            {plugin.platform_config_ready ? '平台凭证就绪' : '平台凭证未配置'}
                          </Tag>
                        )}
                      </Space>
                    </div>
                    {plugin.status !== 'none' && plugin.missing_config_keys.length > 0 && (
                      <div style={{ marginTop: 8, color: '#d46b08', fontSize: 12 }}>
                        {t('缺少配置：{keys}', { keys: plugin.missing_config_keys.map((key) => key.replace(/^tenant:/, '')).join(', ') })}
                      </div>
                    )}
                  </div>
                </Card>
              </Col>
            );
          })}
        </Row>
      )}

      <Modal
        title={t('申请开通 - {name}', { name: applyTarget?.name || '' })}
        open={!!applyTarget}
        onCancel={() => setApplyTarget(null)}
        onOk={() => applyForm.submit()}
        confirmLoading={applying}
        destroyOnClose
      >
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="提交后由平台审核；审核通过前可先填写凭证配置。"
        />
        <Form form={applyForm} layout="vertical" onFinish={handleApply}>
          <Form.Item name="credential_mode" label="凭证模式" rules={[{ required: true }]}>
            <Segmented
              options={(applyTarget?.credential_modes || []).map((mode) => ({
                label: MODE_LABEL[mode] || mode,
                value: mode,
              }))}
            />
          </Form.Item>
          <Form.Item name="note" label="申请备注">
            <Input.TextArea rows={3} maxLength={255} placeholder="选填，例如业务场景或联系方式" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={t('配置凭证 - {name}', { name: configTarget?.name || '' })}
        open={!!configTarget}
        onCancel={() => setConfigTarget(null)}
        onOk={() => configForm.submit()}
        confirmLoading={savingConfig}
        destroyOnClose
        width={620}
      >
        {configTarget?.credential_mode === 'platform_provider' && !configTarget.platform_config_ready && (
          <Alert
            type="warning"
            showIcon
            style={{ marginBottom: 16 }}
            message="平台侧凭证尚未配置，配置完成后仍无法启用，请联系平台管理员。"
          />
        )}
        <Alert
          type="info"
          showIcon
          style={{ marginBottom: 16 }}
          message="密钥字段显示为 ******，保持不变即保留原值；清空并保存会删除该密钥。"
        />
        <Form form={configForm} layout="vertical" onFinish={handleSaveConfig}>
          {(configTarget?.config_schema.fields || []).map((field) => (
            <Form.Item
              key={field.key}
              name={field.key}
              label={field.label}
              rules={field.required ? [{ required: true, message: t('请填写{label}', { label: field.label }) }] : []}
            >
              {field.secret ? (
                <Input.Password placeholder={field.required ? '请输入' : '选填'} />
              ) : (
                <Input placeholder={field.required ? '请输入' : '选填'} />
              )}
            </Form.Item>
          ))}
        </Form>
      </Modal>
    </div>
  );
};

export default PluginMarket;
