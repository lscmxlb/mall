import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Select, Switch, Tabs, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import { appnavApi } from '../../services/api';

const AppNavConfig: React.FC = () => {
  const [activeTab, setActiveTab] = useState('tabbar');
  const [tabbarData, setTabbarData] = useState<any[]>([]);
  const [homeNavData, setHomeNavData] = useState<any[]>([]);
  const [centerNavData, setCenterNavData] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalVisible, setModalVisible] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = async () => {
    setLoading(true);
    try {
      const [t, h, c] = await Promise.all([
        appnavApi.listTabbarAdmin(),
        appnavApi.listHomeNavAdmin(),
        appnavApi.listCenterNavAdmin(),
      ]);
      setTabbarData(t.results || []);
      setHomeNavData(h.results || []);
      setCenterNavData(c.results || []);
    } catch { message.error('获取数据失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  const handleSave = async (values: any) => {
    const typeMap: Record<string, { create: any; update: any; list: any }> = {
      tabbar: { create: appnavApi.createTabbar, update: appnavApi.updateTabbar, set: setTabbarData },
      home: { create: appnavApi.createHomeNav, update: appnavApi.updateHomeNav, set: setHomeNavData },
      center: { create: appnavApi.createCenterNav, update: appnavApi.updateCenterNav, set: setCenterNavData },
    };
    const cfg = typeMap[activeTab];
    try {
      if (editing) {
        await cfg.update(editing.id, values);
        message.success('更新成功');
      } else {
        await cfg.create(values);
        message.success('创建成功');
      }
      setModalVisible(false);
      form.resetFields();
      fetchData();
    } catch { message.error('保存失败'); }
  };

  const handleDelete = async (id: number) => {
    const deleteMap: Record<string, any> = {
      tabbar: appnavApi.deleteTabbar,
      home: appnavApi.deleteHomeNav,
      center: appnavApi.deleteCenterNav,
    };
    try {
      await deleteMap[activeTab](id);
      message.success('删除成功');
      fetchData();
    } catch { message.error('删除失败'); }
  };

  const handleEdit = (record: any) => {
    setEditing(record);
    form.setFieldsValue(record);
    setModalVisible(true);
  };

  const tabTitleMap: Record<string, string> = {
    tabbar: '底部导航栏',
    home: '首页导航',
    center: '个人中心导航',
  };

  const dataMap: Record<string, any[]> = {
    tabbar: tabbarData,
    home: homeNavData,
    center: centerNavData,
  };

  const columns = [
    { title: '名称', dataIndex: activeTab === 'home' ? 'nav_name' : activeTab === 'center' ? 'nav_name' : 'name', key: 'name' },
    { title: '图标', dataIndex: 'icon', key: 'icon', width: 120 },
    { title: '目标路径', dataIndex: 'target_path', key: 'target_path' },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 80 },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80,
      render: (v: boolean) => v ? '启用' : '停用',
    },
    ...(activeTab === 'center' ? [{ title: '需登录', dataIndex: 'need_login', key: 'need_login', width: 80, render: (v: boolean) => v ? '是' : '否' }] : []),
    {
      title: '操作', key: 'action', width: 150,
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => handleEdit(r)}>编辑</Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDelete(r.id)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2>APP导航配置</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditing(null); form.resetFields(); setModalVisible(true); }}>
          添加导航项
        </Button>
      </div>
      <Tabs activeKey={activeTab} onChange={setActiveTab}>
        <Tabs.TabPane tab="底部导航栏" key="tabbar" />
        <Tabs.TabPane tab="首页导航" key="home" />
        <Tabs.TabPane tab="个人中心导航" key="center" />
      </Tabs>
      <h3>{tabTitleMap[activeTab]}</h3>
      <Table columns={columns} dataSource={dataMap[activeTab]} rowKey="id" loading={loading} size="small" />
      <Modal title="编辑导航项" open={modalVisible} onCancel={() => setModalVisible(false)}
        onOk={() => form.submit()}>
        <Form form={form} layout="vertical" onFinish={handleSave}>
          <Form.Item name={activeTab === 'tabbar' ? 'name' : 'nav_name'} label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="icon" label="图标" rules={[{ required: true }]}>
            <Input placeholder="图标类名" />
          </Form.Item>
          {activeTab === 'tabbar' && (
            <Form.Item name="active_icon" label="选中图标">
              <Input placeholder="选中时图标" />
            </Form.Item>
          )}
          <Form.Item name="target_type" label="目标类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '页面', value: 'page' },
              { label: '外部链接', value: 'url' },
              { label: '小程序', value: 'miniapp' },
            ]} />
          </Form.Item>
          <Form.Item name="target_path" label="目标路径" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0}>
            <Input type="number" />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue={true}>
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
