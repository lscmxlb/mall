import React, { useEffect, useState } from 'react';
import {
  Alert,
  AutoComplete,
  Button,
  Form,
  Input,
  InputNumber,
  Modal,
  Popconfirm,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  message,
} from 'antd';
import { ArrowDownOutlined, ArrowUpOutlined, DeleteOutlined, EditOutlined, PlusOutlined } from '@ant-design/icons';
import { appnavApi } from '../../services/api';
import { useI18n } from '../../i18n';

type NavKind = 'tabbar' | 'home' | 'center';

interface NavRecord {
  id: number;
  name?: string;
  nav_name?: string;
  icon: string;
  active_icon?: string;
  target_type: 'page' | 'url' | 'miniapp';
  target_path: string;
  sort_order: number;
  is_active: boolean;
  need_login?: boolean;
}

const KIND_META: Record<NavKind, { label: string; nameField: 'name' | 'nav_name'; hint: string }> = {
  tabbar: {
    label: '底部导航栏',
    nameField: 'name',
    hint: '对应小程序原生 TabBar：仅同步文案与图标，页面顺序仍由小程序工程决定。',
  },
  home: {
    label: '首页导航',
    nameField: 'nav_name',
    hint: '首页快捷入口宫格，按排序值从小到大展示，建议配置 4–8 项。',
  },
  center: {
    label: '个人中心导航',
    nameField: 'nav_name',
    hint: '个人中心功能菜单，可配置是否需要登录后访问。',
  },
};

const TARGET_OPTIONS = [
  { label: '小程序页面', value: 'page' },
  { label: '外部链接', value: 'url' },
  { label: '其他小程序', value: 'miniapp' },
];

const PATH_PRESETS = [
  { value: '/pages/index/index', label: '首页 /pages/index/index' },
  { value: '/pages/category/index', label: '分类 /pages/category/index' },
  { value: '/pages/cart/index', label: '购物车 /pages/cart/index' },
  { value: '/pages/user/index', label: '我的 /pages/user/index' },
  { value: '/pages/product/list', label: '商品列表 /pages/product/list' },
  { value: '/pages/order/list', label: '我的订单 /pages/order/list' },
  { value: '/pages/address/list', label: '收货地址 /pages/address/list' },
  { value: '/pages/webview/index?url=https://', label: '外部网页 /pages/webview/index?url=…' },
];

const getList: Record<NavKind, () => Promise<any>> = {
  tabbar: appnavApi.listTabbarAdmin,
  home: appnavApi.listHomeNavAdmin,
  center: appnavApi.listCenterNavAdmin,
};
const createItem: Record<NavKind, (data: any) => Promise<any>> = {
  tabbar: appnavApi.createTabbar,
  home: appnavApi.createHomeNav,
  center: appnavApi.createCenterNav,
};
const updateItem: Record<NavKind, (id: number, data: any) => Promise<any>> = {
  tabbar: appnavApi.updateTabbar,
  home: appnavApi.updateHomeNav,
  center: appnavApi.updateCenterNav,
};
const deleteItem: Record<NavKind, (id: number) => Promise<any>> = {
  tabbar: appnavApi.deleteTabbar,
  home: appnavApi.deleteHomeNav,
  center: appnavApi.deleteCenterNav,
};

const AppNavConfig: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavKind>('tabbar');
  const [data, setData] = useState<Record<NavKind, NavRecord[]>>({ tabbar: [], home: [], center: [] });
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<NavRecord | null>(null);
  const [saving, setSaving] = useState(false);
  const [form] = Form.useForm();
  const { t } = useI18n();
  const targetType = Form.useWatch('target_type', form) || 'page';
  const meta = KIND_META[activeTab];

  const fetchData = async () => {
    setLoading(true);
    try {
      const [tabbar, home, center] = await Promise.all([
        getList.tabbar(),
        getList.home(),
        getList.center(),
      ]);
      setData({
        tabbar: tabbar.data?.results || [],
        home: home.data?.results || [],
        center: center.data?.results || [],
      });
    } catch (error: any) {
      message.error(error?.message || '获取导航配置失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ target_type: 'page', sort_order: 0, is_active: true, need_login: false });
    setModalVisible(true);
  };

  const openEdit = (record: NavRecord) => {
    setEditing(record);
    form.resetFields();
    form.setFieldsValue({
      ...record,
      [meta.nameField]: record.name || record.nav_name,
    });
    setModalVisible(true);
  };

  const handleSave = async (values: any) => {
    setSaving(true);
    try {
      if (editing) {
        await updateItem[activeTab](editing.id, values);
        message.success('更新成功');
      } else {
        await createItem[activeTab](values);
        message.success('创建成功');
      }
      setModalVisible(false);
      setEditing(null);
      form.resetFields();
      fetchData();
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (record: NavRecord) => {
    try {
      await deleteItem[activeTab](record.id);
      message.success('删除成功');
      fetchData();
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const handleToggle = async (record: NavRecord, checked: boolean) => {
    try {
      await updateItem[activeTab](record.id, { is_active: checked });
      setData((prev) => ({
        ...prev,
        [activeTab]: prev[activeTab].map((item) =>
          item.id === record.id ? { ...item, is_active: checked } : item,
        ),
      }));
      message.success(checked ? '已启用' : '已停用');
    } catch (error: any) {
      message.error(error?.message || '操作失败');
    }
  };

  const handleMove = async (record: NavRecord, direction: -1 | 1) => {
    const list = data[activeTab];
    const index = list.findIndex((item) => item.id === record.id);
    const targetIndex = index + direction;
    if (targetIndex < 0 || targetIndex >= list.length) return;
    const other = list[targetIndex];
    try {
      await Promise.all([
        updateItem[activeTab](record.id, { sort_order: targetIndex }),
        updateItem[activeTab](other.id, { sort_order: index }),
      ]);
      fetchData();
    } catch (error: any) {
      message.error(error?.message || '排序失败');
    }
  };

  const columns = [
    {
      title: '名称',
      key: 'name',
      render: (_: unknown, record: NavRecord) => record.name || record.nav_name,
    },
    {
      title: '图标',
      dataIndex: 'icon',
      key: 'icon',
      width: 140,
      render: (value: string) =>
        /^https?:\/\//.test(value) ? <img src={value} alt="" style={{ width: 24, height: 24 }} /> : value,
    },
    {
      title: '目标',
      key: 'target',
      render: (_: unknown, record: NavRecord) => (
        <Space direction="vertical" size={0}>
          <Tag color={record.target_type === 'page' ? 'blue' : record.target_type === 'url' ? 'orange' : 'purple'}>
            {TARGET_OPTIONS.find((option) => option.value === record.target_type)?.label}
          </Tag>
          <span style={{ color: '#888', fontSize: 12 }}>{record.target_path}</span>
        </Space>
      ),
    },
    ...(activeTab === 'center'
      ? [
          {
            title: '需登录',
            dataIndex: 'need_login',
            key: 'need_login',
            width: 80,
            render: (value: boolean) => (value ? <Tag color="red">是</Tag> : '否'),
          },
        ]
      : []),
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 70 },
    {
      title: '启用',
      dataIndex: 'is_active',
      key: 'is_active',
      width: 70,
      render: (value: boolean, record: NavRecord) => (
        <Switch size="small" checked={value} onChange={(checked) => handleToggle(record, checked)} />
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 210,
      render: (_: unknown, record: NavRecord) => (
        <Space size={4}>
          <Button
            size="small"
            icon={<ArrowUpOutlined />}
            disabled={data[activeTab][0]?.id === record.id}
            onClick={() => handleMove(record, -1)}
          />
          <Button
            size="small"
            icon={<ArrowDownOutlined />}
            disabled={data[activeTab][data[activeTab].length - 1]?.id === record.id}
            onClick={() => handleMove(record, 1)}
          />
          <Button size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>
            编辑
          </Button>
          <Popconfirm title="确认删除该导航项？" onConfirm={() => handleDelete(record)}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const pathPlaceholder =
    targetType === 'url'
      ? 'https://example.com'
      : targetType === 'miniapp'
        ? '目标小程序 AppID 或路径'
        : '/pages/product/list';

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2>APP导航配置</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
          添加导航项
        </Button>
      </div>
      <Alert type="info" showIcon message={meta.hint} style={{ marginBottom: 16 }} />
      <Tabs
        activeKey={activeTab}
        onChange={(key) => setActiveTab(key as NavKind)}
        items={(Object.keys(KIND_META) as NavKind[]).map((kind) => ({
          key: kind,
          label: `${t(KIND_META[kind].label)} (${data[kind].length})`,
        }))}
      />
      <Table
        columns={columns}
        dataSource={data[activeTab]}
        rowKey="id"
        loading={loading}
        size="small"
        pagination={false}
      />
      <Modal
        title={t(`${editing ? '编辑' : '新增'}${meta.label}导航项`)}
        open={modalVisible}
        confirmLoading={saving}
        onCancel={() => {
          setModalVisible(false);
          setEditing(null);
        }}
        onOk={() => form.submit()}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item
            name={meta.nameField}
            label="名称"
            rules={[{ required: true, message: '请输入导航名称' }]}
          >
            <Input maxLength={50} placeholder="显示在小程序上的文案" />
          </Form.Item>
          <Form.Item name="icon" label="图标" rules={[{ required: true, message: '请输入图标' }]}>
            <Input maxLength={100} placeholder="Emoji、图标类名或图片 URL" />
          </Form.Item>
          {activeTab === 'tabbar' && (
            <Form.Item name="active_icon" label="选中图标">
              <Input maxLength={100} placeholder="选中时使用的图标，可留空" />
            </Form.Item>
          )}
          <Form.Item name="target_type" label="目标类型" rules={[{ required: true }]}>
            <Select options={TARGET_OPTIONS} />
          </Form.Item>
          <Form.Item
            name="target_path"
            label="目标路径"
            rules={[
              { required: true, message: '请输入目标路径' },
              {
                validator: (_, value: string) => {
                  if (!value || targetType !== 'url' || /^https?:\/\//i.test(value)) {
                    return Promise.resolve();
                  }
                  return Promise.reject(new Error('外部链接需以 http:// 或 https:// 开头'));
                },
              },
            ]}
          >
            <AutoComplete
              options={targetType === 'page' ? PATH_PRESETS : []}
              placeholder={pathPlaceholder}
              filterOption={(input, option) =>
                String(option?.value || '').toLowerCase().includes(input.toLowerCase())
              }
            />
          </Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0} tooltip="数值越小越靠前">
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue>
            <Switch />
          </Form.Item>
          {activeTab === 'center' && (
            <Form.Item name="need_login" label="需要登录" valuePropName="checked" initialValue={false}>
              <Switch />
            </Form.Item>
          )}
        </Form>
      </Modal>
    </div>
  );
};

export default AppNavConfig;
