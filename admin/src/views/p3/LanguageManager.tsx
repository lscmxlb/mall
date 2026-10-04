import React, { useState, useEffect } from 'react';
import { Table, Button, Modal, Form, Input, Switch, Tag, Space, message, Popconfirm } from 'antd';
import { PlusOutlined, EditOutlined, DeleteOutlined, TranslationOutlined } from '@ant-design/icons';
import { languageApi, translationApi } from '../../services/api';

const LanguageManager: React.FC = () => {
  const [languages, setLanguages] = useState<any[]>([]);
  const [translations, setTranslations] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [langModalVisible, setLangModalVisible] = useState(false);
  const [transModalVisible, setTransModalVisible] = useState(false);
  const [editingLang, setEditingLang] = useState<any>(null);
  const [editingTrans, setEditingTrans] = useState<any>(null);
  const [langForm] = Form.useForm();
  const [transForm] = Form.useForm();

  const fetchLanguages = async () => {
    setLoading(true);
    try {
      const res = await languageApi.listLanguages();
      setLanguages(res.results || []);
    } catch { message.error('获取语言失败'); }
    finally { setLoading(false); }
  };

  const fetchTranslations = async () => {
    try {
      const res = await translationApi.listTranslations();
      setTranslations(res.results || []);
    } catch { message.error('获取翻译失败'); }
  };

  useEffect(() => { fetchLanguages(); fetchTranslations(); }, []);

  const handleLangSave = async (values: any) => {
    try {
      if (editingLang) {
        await languageApi.updateLanguage(editingLang.id, values);
        message.success('更新成功');
      } else {
        await languageApi.createLanguage(values);
        message.success('创建成功');
      }
      setLangModalVisible(false);
      langForm.resetFields();
      fetchLanguages();
    } catch { message.error('保存失败'); }
  };

  const handleTransSave = async (values: any) => {
    try {
      if (editingTrans) {
        await translationApi.updateTranslation(editingTrans.id, values);
        message.success('更新成功');
      } else {
        await translationApi.createTranslation(values);
        message.success('创建成功');
      }
      setTransModalVisible(false);
      transForm.resetFields();
      fetchTranslations();
    } catch { message.error('保存失败'); }
  };

  const handleDeleteLang = async (id: number) => {
    try {
      await languageApi.deleteLanguage(id);
      message.success('删除成功');
      fetchLanguages();
    } catch { message.error('删除失败'); }
  };

  const langColumns = [
    { title: '语言名称', dataIndex: 'name', key: 'name' },
    { title: '代码', dataIndex: 'code', key: 'code' },
    { title: '默认', dataIndex: 'is_default', key: 'is_default', width: 60, render: (v: boolean) => v ? '是' : '' },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 80,
      render: (v: boolean) => <Tag color={v ? 'success' : 'default'}>{v ? '启用' : '停用'}</Tag>,
    },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 60 },
    {
      title: '操作', key: 'action',
      render: (_: any, r: any) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => { setEditingLang(r); langForm.setFieldsValue(r); setLangModalVisible(true); }}>编辑</Button>
          <Popconfirm title="确认删除?" onConfirm={() => handleDeleteLang(r.id)}>
            <Button size="small" danger icon={<DeleteOutlined />}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const transColumns = [
    { title: '翻译键', dataIndex: ['key', 'key'], key: 'key' },
    { title: '模块', dataIndex: ['key', 'module'], key: 'module', width: 100 },
    { title: '语言', dataIndex: ['language', 'code'], key: 'language_code', width: 100 },
    { title: '翻译内容', dataIndex: 'value', key: 'value', ellipsis: true },
    {
      title: '操作', key: 'action', width: 100,
      render: (_: any, r: any) => (
        <Button size="small" icon={<EditOutlined />} onClick={() => { setEditingTrans(r); transForm.setFieldsValue({ key_id: r.key.id, language_id: r.language.id, value: r.value }); setTransModalVisible(true); }}>编辑</Button>
      ),
    },
  ];

  return (
    <div>
      <h2>多语言管理</h2>
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
          <h3>语言列表</h3>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingLang(null); langForm.resetFields(); setLangModalVisible(true); }}>
            添加语言
          </Button>
        </div>
        <Table columns={langColumns} dataSource={languages} rowKey="id" loading={loading} size="small" pagination={false} />
      </div>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
          <h3><TranslationOutlined /> 翻译列表</h3>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditingTrans(null); transForm.resetFields(); setTransModalVisible(true); }}>
            添加翻译
          </Button>
        </div>
        <Table columns={transColumns} dataSource={translations} rowKey="id" size="small" />
      </div>
      <Modal title={editingLang ? '编辑语言' : '添加语言'} open={langModalVisible} onCancel={() => setLangModalVisible(false)}
        onOk={() => langForm.submit()}>
        <Form form={langForm} layout="vertical" onFinish={handleLangSave}>
          <Form.Item name="code" label="语言代码" rules={[{ required: true }]}>
            <Input placeholder="如: zh-CN, en-US" />
          </Form.Item>
          <Form.Item name="name" label="语言名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="is_default" label="默认语言" valuePropName="checked" initialValue={false}>
            <Switch />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked" initialValue={true}>
            <Switch />
          </Form.Item>
          <Form.Item name="sort_order" label="排序" initialValue={0}>
            <Input type="number" />
          </Form.Item>
        </Form>
      </Modal>
      <Modal title={editingTrans ? '编辑翻译' : '添加翻译'} open={transModalVisible} onCancel={() => setTransModalVisible(false)}
        onOk={() => transForm.submit()}>
        <Form form={transForm} layout="vertical" onFinish={handleTransSave}>
          <Form.Item name="key_id" label="翻译键ID" rules={[{ required: true }]}>
            <Input type="number" />
          </Form.Item>
          <Form.Item name="language_id" label="语言ID" rules={[{ required: true }]}>
            <Input type="number" />
          </Form.Item>
          <Form.Item name="value" label="翻译内容" rules={[{ required: true }]}>
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default LanguageManager;
