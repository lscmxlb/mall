import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert, Button, Form, Input, Modal, Popconfirm, Progress, Select, Space, Switch,
  Table, Tabs, Tag, Tooltip, message,
} from 'antd';
import {
  CloudDownloadOutlined, DeleteOutlined, EditOutlined, ImportOutlined, PlusOutlined,
  ReloadOutlined, SaveOutlined, TranslationOutlined,
} from '@ant-design/icons';
import { i18nApi } from '../../services/api';
import { useI18n } from '../../i18n';

interface LanguageRow {
  id: number;
  code: string;
  name: string;
  is_default: boolean;
  is_active: boolean;
  sort_order: number;
  translation_count: number;
}

interface CatalogRow {
  id: number;
  key: string;
  module: string;
  description: string;
  translations: Record<string, string>;
}

const LanguageManager: React.FC = () => {
  const { t } = useI18n();
  const [languages, setLanguages] = useState<LanguageRow[]>([]);
  const [languagesLoading, setLanguagesLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('languages');

  const [targetLang, setTargetLang] = useState('');
  const [rows, setRows] = useState<CatalogRow[]>([]);
  const [total, setTotal] = useState(0);
  const [translated, setTranslated] = useState(0);
  const [modules, setModules] = useState<string[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [search, setSearch] = useState('');
  const [moduleFilter, setModuleFilter] = useState('');
  const [edited, setEdited] = useState<Record<number, string>>({});
  const [saving, setSaving] = useState(false);

  const [langModalOpen, setLangModalOpen] = useState(false);
  const [editingLang, setEditingLang] = useState<LanguageRow | null>(null);
  const [langForm] = Form.useForm();

  const [keyModalOpen, setKeyModalOpen] = useState(false);
  const [keyForm] = Form.useForm();
  const [importOpen, setImportOpen] = useState(false);
  const [importForm] = Form.useForm();

  const translatableLanguages = useMemo(
    () => languages.filter((language) => !language.is_default),
    [languages],
  );

  const loadLanguages = useCallback(async () => {
    setLanguagesLoading(true);
    try {
      const res = await i18nApi.listLanguages();
      const results: LanguageRow[] = res.data?.results || [];
      setLanguages(results);
      setTargetLang((current) => {
        if (current && results.some((item) => item.code === current && !item.is_default)) return current;
        return results.find((item) => !item.is_default)?.code || '';
      });
      return results;
    } catch (error: any) {
      message.error(error?.message || '获取语言失败');
      return [];
    } finally {
      setLanguagesLoading(false);
    }
  }, []);

  const loadCatalog = useCallback(async () => {
    if (!targetLang) {
      setRows([]);
      setTotal(0);
      setTranslated(0);
      return;
    }
    setCatalogLoading(true);
    try {
      const res = await i18nApi.catalog({
        language: targetLang,
        page,
        page_size: pageSize,
        search: search || undefined,
        module: moduleFilter || undefined,
      });
      setRows(res.data?.results || []);
      setTotal(res.data?.count || 0);
      setTranslated(res.data?.translated || 0);
      setModules(res.data?.modules || []);
      setEdited({});
    } catch (error: any) {
      message.error(error?.message || '获取词条失败');
    } finally {
      setCatalogLoading(false);
    }
  }, [targetLang, page, pageSize, search, moduleFilter]);

  useEffect(() => { loadLanguages(); }, [loadLanguages]);
  useEffect(() => { loadCatalog(); }, [loadCatalog]);

  const openLanguageModal = (record?: LanguageRow) => {
    setEditingLang(record || null);
    langForm.setFieldsValue(record || {
      code: '', name: '', is_default: false, is_active: true, sort_order: 0,
    });
    setLangModalOpen(true);
  };

  const handleLanguageSave = async () => {
    const values = await langForm.validateFields();
    try {
      if (editingLang) {
        await i18nApi.updateLanguage(editingLang.id, values);
        message.success('更新成功');
      } else {
        await i18nApi.createLanguage(values);
        message.success('创建成功');
      }
      setLangModalOpen(false);
      await loadLanguages();
      await loadCatalog();
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const handleLanguageDelete = async (record: LanguageRow) => {
    try {
      await i18nApi.deleteLanguage(record.id);
      message.success('删除成功');
      await loadLanguages();
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const handleRowSave = async (row: CatalogRow) => {
    const value = edited[row.id] ?? row.translations[targetLang] ?? '';
    try {
      await i18nApi.saveTranslation({ key_id: row.id, language: targetLang, value });
      setRows((prev) => prev.map((item) => (
        item.id === row.id ? { ...item, translations: { ...item.translations, [targetLang]: value } } : item
      )));
      setTranslated((prev) => (
        row.translations[targetLang] ? prev : prev + (value ? 1 : 0)
      ));
      setEdited((prev) => {
        const next = { ...prev };
        delete next[row.id];
        return next;
      });
      message.success('已保存');
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    }
  };

  const handleBulkSave = async () => {
    const items = Object.entries(edited).map(([keyId, value]) => ({
      key_id: Number(keyId),
      value,
    }));
    if (!items.length) return;
    setSaving(true);
    try {
      await i18nApi.bulkSave({ language: targetLang, items });
      message.success(t('已保存 {count} 条翻译', { count: items.length }));
      await loadCatalog();
      await loadLanguages();
    } catch (error: any) {
      message.error(error?.message || '保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleKeyCreate = async () => {
    const values = await keyForm.validateFields();
    try {
      await i18nApi.createKey(values);
      message.success('词条已创建');
      setKeyModalOpen(false);
      keyForm.resetFields();
      await loadCatalog();
    } catch (error: any) {
      message.error(error?.message || '创建失败');
    }
  };

  const handleKeyDelete = async (row: CatalogRow) => {
    try {
      await i18nApi.deleteKey(row.id);
      message.success('删除成功');
      await loadCatalog();
    } catch (error: any) {
      message.error(error?.message || '删除失败');
    }
  };

  const handleImport = async () => {
    const values = await importForm.validateFields();
    let entries: Record<string, string>;
    try {
      const parsed = JSON.parse(values.entries);
      entries = parsed.messages && typeof parsed.messages === 'object' ? parsed.messages : parsed;
      if (!entries || typeof entries !== 'object' || Array.isArray(entries)) {
        throw new Error(t('JSON 需为 {源文案: 译文}'));
      }
    } catch (error: any) {
      message.error(error?.message || 'JSON 格式不正确');
      return;
    }
    try {
      const res = await i18nApi.bulkSave({
        language: targetLang,
        module: values.module || 'common',
        entries,
      });
      message.success(t('导入 {saved} 条，新建词条 {created} 个', { saved: res.data?.saved || 0, created: res.data?.created_keys || 0 }));
      setImportOpen(false);
      importForm.resetFields();
      await loadCatalog();
    } catch (error: any) {
      message.error(error?.message || '导入失败');
    }
  };

  const handleExport = async () => {
    try {
      const res = await i18nApi.messages(targetLang);
      const content = JSON.stringify({
        locale: targetLang,
        name: res.data?.name,
        messages: res.data?.messages || {},
      }, null, 2);
      const blob = new Blob([content], { type: 'application/json;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${targetLang}.json`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (error: any) {
      message.error(error?.message || '导出失败');
    }
  };

  const dirtyCount = Object.keys(edited).length;
  const coverage = total ? Math.round((translated / total) * 100) : 0;

  const languageColumns = [
    { title: '语言名称', dataIndex: 'name', key: 'name' },
    { title: '语言代码', dataIndex: 'code', key: 'code', width: 120 },
    {
      title: '默认', dataIndex: 'is_default', key: 'is_default', width: 80,
      render: (value: boolean) => (value ? <Tag color="blue">默认</Tag> : ''),
    },
    {
      title: '状态', dataIndex: 'is_active', key: 'is_active', width: 90,
      render: (value: boolean) => (
        <Tag color={value ? 'success' : 'default'}>{value ? '启用' : '停用'}</Tag>
      ),
    },
    {
      title: '翻译数', dataIndex: 'translation_count', key: 'translation_count', width: 90,
      render: (value: number) => value || 0,
    },
    { title: '排序', dataIndex: 'sort_order', key: 'sort_order', width: 70 },
    {
      title: '操作', key: 'action', width: 170,
      render: (_: any, record: LanguageRow) => (
        <Space>
          <Button size="small" icon={<EditOutlined />} onClick={() => openLanguageModal(record)}>编辑</Button>
          <Popconfirm
            title="确认删除?"
            description="删除语言会同时删除其全部翻译。"
            onConfirm={() => handleLanguageDelete(record)}
            disabled={record.is_default}
          >
            <Button size="small" danger icon={<DeleteOutlined />} disabled={record.is_default}>删除</Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const catalogColumns = [
    {
      title: '源文案', dataIndex: 'key', key: 'key',
      render: (value: string, record: CatalogRow) => (
        <Tooltip title={record.description || value}>
          <span>{value}</span>
        </Tooltip>
      ),
    },
    {
      title: '模块', dataIndex: 'module', key: 'module', width: 110,
      render: (value: string) => <Tag>{value || 'common'}</Tag>,
    },
    {
      title: '译文', key: 'translation',
      render: (_: any, record: CatalogRow) => {
        const original = record.translations[targetLang] || '';
        const value = edited[record.id] ?? original;
        return (
          <Input
            value={value}
            placeholder="未翻译，留空则回退源文案"
            onChange={(event) => setEdited((prev) => ({ ...prev, [record.id]: event.target.value }))}
            onPressEnter={() => handleRowSave(record)}
          />
        );
      },
    },
    {
      title: '状态', key: 'status', width: 90,
      render: (_: any, record: CatalogRow) => {
        const value = edited[record.id] ?? record.translations[targetLang] ?? '';
        return value
          ? <Tag color="success">已翻译</Tag>
          : <Tag>未翻译</Tag>;
      },
    },
    {
      title: '操作', key: 'action', width: 150,
      render: (_: any, record: CatalogRow) => (
        <Space>
          <Button size="small" icon={<SaveOutlined />} onClick={() => handleRowSave(record)}>保存</Button>
          <Popconfirm title="确认删除该词条?" onConfirm={() => handleKeyDelete(record)}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const languageTab = (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <div>
          <h3 style={{ margin: 0 }}>语言列表</h3>
          <div style={{ color: '#8c8c8c', marginTop: 4 }}>
            默认语言直接使用源文案；其他语言缺失译文时自动回退源文案。
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={loadLanguages} loading={languagesLoading}>刷新</Button>
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openLanguageModal()}>添加语言</Button>
        </Space>
      </div>
      <Table
        columns={languageColumns}
        dataSource={languages}
        rowKey="id"
        loading={languagesLoading}
        size="small"
        pagination={false}
      />
    </div>
  );

  const catalogTab = (
    <div>
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="翻译以源文案为键；管理后台、H5 与小程序共用同一份词典，保存后刷新客户端即可生效。"
      />
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', marginBottom: 16 }}>
        <Select
          style={{ width: 180 }}
          placeholder="选择目标语言"
          value={targetLang || undefined}
          onChange={(value) => { setTargetLang(value); setPage(1); }}
          options={translatableLanguages.map((language) => ({
            value: language.code,
            label: `${language.name} (${language.code})`,
          }))}
        />
        <Select
          style={{ width: 160 }}
          allowClear
          placeholder="全部模块"
          value={moduleFilter || undefined}
          onChange={(value) => { setModuleFilter(value || ''); setPage(1); }}
          options={modules.map((module) => ({ value: module, label: module }))}
        />
        <Input.Search
          allowClear
          style={{ width: 240 }}
          placeholder="搜索源文案或描述"
          onSearch={(value) => { setSearch(value.trim()); setPage(1); }}
        />
        <Button icon={<ReloadOutlined />} onClick={loadCatalog}>刷新</Button>
        <Button icon={<PlusOutlined />} onClick={() => { keyForm.resetFields(); setKeyModalOpen(true); }}>新增词条</Button>
        <Button icon={<ImportOutlined />} onClick={() => { importForm.resetFields(); setImportOpen(true); }} disabled={!targetLang}>批量导入</Button>
        <Button icon={<CloudDownloadOutlined />} onClick={handleExport} disabled={!targetLang}>导出 JSON</Button>
        <Button
          type="primary"
          icon={<SaveOutlined />}
          onClick={handleBulkSave}
          loading={saving}
          disabled={!dirtyCount}
        >
          保存修改{dirtyCount ? ` (${dirtyCount})` : ''}
        </Button>
      </div>

      {!targetLang && (
        <Alert type="warning" showIcon message="请先添加一个非默认语言，再进行翻译。" />
      )}

      {targetLang && (
        <>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16, marginBottom: 12 }}>
            <span>
              词条总数 <strong>{total}</strong>，已翻译 <strong>{translated}</strong>
            </span>
            <Progress percent={coverage} size="small" style={{ maxWidth: 260 }} />
          </div>
          <Table
            columns={catalogColumns}
            dataSource={rows}
            rowKey="id"
            loading={catalogLoading}
            size="small"
            pagination={{
              current: page,
              pageSize,
              total,
              showSizeChanger: true,
              showTotal: (count) => t('共 {count} 条', { count }),
              onChange: (nextPage, nextSize) => {
                setPage(nextPage);
                setPageSize(nextSize);
              },
            }}
          />
        </>
      )}
    </div>
  );

  return (
    <div>
      <h2>多语言管理</h2>
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={[
          { key: 'languages', label: '语言设置', children: languageTab },
          { key: 'catalog', label: <span><TranslationOutlined /> 翻译词条</span>, children: catalogTab },
        ]}
      />

      <Modal
        title={editingLang ? '编辑语言' : '添加语言'}
        open={langModalOpen}
        onCancel={() => setLangModalOpen(false)}
        onOk={handleLanguageSave}
        destroyOnHidden
      >
        <Form form={langForm} layout="vertical">
          <Form.Item
            name="code"
            label="语言代码"
            rules={[
              { required: true, message: '请输入语言代码' },
              { pattern: /^[A-Za-z]{2,8}(-[A-Za-z0-9]{2,8})?$/, message: '格式如 zh-CN、en-US' },
            ]}
          >
            <Input placeholder="如: zh-CN, en-US" />
          </Form.Item>
          <Form.Item name="name" label="语言名称" rules={[{ required: true, message: '请输入语言名称' }]}>
            <Input placeholder="如: 简体中文, English" />
          </Form.Item>
          <Form.Item name="is_default" label="默认语言" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="is_active" label="启用" valuePropName="checked">
            <Switch />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <Input type="number" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新增词条"
        open={keyModalOpen}
        onCancel={() => setKeyModalOpen(false)}
        onOk={handleKeyCreate}
        destroyOnHidden
      >
        <Form form={keyForm} layout="vertical">
          <Form.Item name="key" label="源文案" rules={[{ required: true, message: '请输入源文案' }]}>
            <Input.TextArea rows={2} placeholder="界面中显示的原始中文文案" />
          </Form.Item>
          <Form.Item name="module" label="所属模块" initialValue="common">
            <Input placeholder="common / admin / mall ..." />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input placeholder="便于翻译人员理解上下文（选填）" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={t('批量导入到 {lang}', { lang: targetLang || '-' })}
        open={importOpen}
        onCancel={() => setImportOpen(false)}
        onOk={handleImport}
        width={640}
        destroyOnHidden
      >
        <Form form={importForm} layout="vertical">
          <Form.Item name="module" label="模块" initialValue="common">
            <Input />
          </Form.Item>
          <Form.Item
            name="entries"
            label="JSON"
            rules={[{ required: true, message: '请粘贴 JSON' }]}
            extra='格式：{ "源文案": "译文" }，也支持 { "messages": { ... } }'
          >
            <Input.TextArea rows={10} style={{ fontFamily: 'monospace' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default LanguageManager;
