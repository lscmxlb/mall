import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Drawer, Form, Input, Modal, Popconfirm, Select, Space, Table, Tabs, Tag,
  Typography, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { knowledgeApi } from '../../services/api';

const ENTRY_TYPES = [
  { label: '文章', value: 'article' },
  { label: '常见问题', value: 'faq' },
  { label: '操作指引', value: 'howto' },
];
const STATUS: Record<string, { text: string; color: string }> = {
  draft: { text: '草稿', color: 'default' },
  published: { text: '已发布', color: 'success' },
  archived: { text: '已归档', color: 'warning' },
};

const tabFromPath = (path: string) => {
  if (path.includes('/knowledge/categories')) return 'categories';
  if (path.includes('/knowledge/config')) return 'config';
  return 'entries';
};

const KnowledgeCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [entries, setEntries] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [keyword, setKeyword] = useState('');
  const [categories, setCategories] = useState<any[]>([]);
  const [synonyms, setSynonyms] = useState<any[]>([]);
  const [stopwords, setStopwords] = useState<any[]>([]);

  const [entryModal, setEntryModal] = useState(false);
  const [entryEdit, setEntryEdit] = useState<any>(null);
  const [entryForm] = Form.useForm();
  const [categoryModal, setCategoryModal] = useState(false);
  const [categoryEdit, setCategoryEdit] = useState<any>(null);
  const [categoryForm] = Form.useForm();
  const [synonymForm] = Form.useForm();
  const [stopwordForm] = Form.useForm();
  const [detail, setDetail] = useState<any>(null);
  const [commentForm] = Form.useForm();

  const categoryOptions = useMemo(
    () => categories.map((c) => ({ label: `${c.name}（${c.code}）`, value: c.id }))
      .concat([]),
    [categories],
  );

  const after = (msg: string) => { message.success(msg); };

  const loadEntries = async (p = page) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20 };
      if (keyword.trim()) params.q = keyword.trim();
      if (statusFilter) params.status = statusFilter;
      const res = await knowledgeApi.entries(params);
      setEntries(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载知识条目失败');
    } finally { setLoading(false); }
  };
  const loadCategories = async () => {
    try {
      const res = await knowledgeApi.categories();
      setCategories(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载分类失败'); }
  };
  const loadConfig = async () => {
    try {
      const [s, w] = await Promise.all([
        knowledgeApi.synonyms(),
        knowledgeApi.stopwords(),
      ]);
      setSynonyms(s.data?.results || []);
      setStopwords(w.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载检索配置失败'); }
  };

  useEffect(() => {
    loadCategories();
  }, []);
  useEffect(() => {
    if (tab === 'entries') loadEntries(1);
    if (tab === 'config') loadConfig();
  }, [tab, statusFilter]);

  const openEntry = (row?: any) => {
    setEntryEdit(row || null);
    entryForm.resetFields();
    if (row) {
      entryForm.setFieldsValue({ ...row, category_id: row.category });
      if (row.content === undefined) {
        knowledgeApi.entryDetail(row.id).then((res) => {
          entryForm.setFieldsValue({ content: res.data?.content });
        });
      }
    } else entryForm.setFieldsValue({ entry_type: 'article' });
    setEntryModal(true);
  };
  const saveEntry = async () => {
    const values = await entryForm.validateFields();
    try {
      if (entryEdit) await knowledgeApi.updateEntry(entryEdit.id, values);
      else await knowledgeApi.createEntry(values);
      setEntryModal(false);
      after('知识条目已保存');
      loadEntries(entryEdit ? page : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const openCategory = (row?: any) => {
    setCategoryEdit(row || null);
    categoryForm.resetFields();
    if (row) categoryForm.setFieldsValue({ ...row, parent_id: row.parent });
    setCategoryModal(true);
  };
  const saveCategory = async () => {
    const values = await categoryForm.validateFields();
    try {
      if (categoryEdit) await knowledgeApi.updateCategory(categoryEdit.id, values);
      else await knowledgeApi.createCategory(values);
      setCategoryModal(false);
      after('分类已保存');
      loadCategories();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const showDetail = async (row: any) => {
    try {
      const res = await knowledgeApi.entryDetail(row.id);
      setDetail(res.data);
      commentForm.resetFields();
      loadEntries(page);
    } catch (e: any) { message.error(e?.message || '加载详情失败'); }
  };

  const addComment = async () => {
    const values = await commentForm.validateFields();
    try {
      await knowledgeApi.addComment(detail.id, values);
      commentForm.resetFields();
      after('评论已添加');
      showDetail(detail);
    } catch (e: any) { message.error(e?.message || '添加失败'); }
  };

  return (
    <div>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'entries', label: '知识条目',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <Permission required="knowledge:entry:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openEntry()}>
                      新建条目
                    </Button>
                  </Permission>
                  <Select allowClear placeholder="状态" style={{ width: 120 }}
                          value={statusFilter} onChange={setStatusFilter}
                          options={Object.entries(STATUS).map(([value, v]) => ({
                            label: v.text, value,
                          }))} />
                  <Input.Search allowClear placeholder="全文检索：标题/正文/标签" style={{ width: 260 }}
                                value={keyword} onChange={(e) => setKeyword(e.target.value)}
                                onSearch={() => loadEntries(1)} />
                  <Button icon={<ReloadOutlined />} onClick={() => loadEntries(1)}>刷新</Button>
                  <Permission required="knowledge:entry:manage">
                    <Popconfirm title="重建全部条目的倒排索引？" onConfirm={async () => {
                      try {
                        const res = await knowledgeApi.reindex();
                        after(`索引已重建（${res.data?.entries ?? 0} 条）`);
                        loadEntries(1);
                      } catch (e: any) { message.error(e?.message || '重建失败'); }
                    }}>
                      <Button>重建索引</Button>
                    </Popconfirm>
                  </Permission>
                </Space>
                <Table
                  size="small" rowKey="id" loading={loading} dataSource={entries}
                  pagination={{
                    current: page, total: count, pageSize: 20,
                    onChange: (p) => loadEntries(p),
                  }}
                  columns={[
                    { title: '编号', dataIndex: 'code', width: 150 },
                    {
                      title: '标题', dataIndex: 'title',
                      render: (v: string, row: any) => (
                        <div>
                          <a onClick={() => showDetail(row)}>{v}</a>
                          {row.snippet && (
                            <div style={{ color: '#8c8c8c', fontSize: 12, whiteSpace: 'normal' }}>
                              {row.snippet}
                            </div>
                          )}
                        </div>
                      ),
                    },
                    {
                      title: '相关度', dataIndex: 'score', width: 80,
                      render: (v: number | null) => (v == null ? '-' : Number(v).toFixed(2)),
                    },
                    { title: '分类', dataIndex: 'category_name', width: 110 },
                    { title: '类型', dataIndex: 'entry_type_display', width: 100 },
                    {
                      title: '状态', dataIndex: 'status', width: 90, render: (v: string) => (
                        <Tag color={STATUS[v]?.color}>{STATUS[v]?.text || v}</Tag>
                      ),
                    },
                    { title: '阅读', dataIndex: 'view_count', width: 70 },
                    { title: '评论', dataIndex: 'comment_count', width: 70 },
                    { title: '更新', dataIndex: 'updated_at', width: 130,
                      render: (v: string) => dayjs(v).format('MM-DD HH:mm') },
                    {
                      title: '操作', width: 180, render: (_: any, row: any) => (
                        <Space>
                          <Permission required="knowledge:entry:manage">
                            <a onClick={() => openEntry(row)}>编辑</a>
                          </Permission>
                          {row.status !== 'published' && (
                            <Permission required="knowledge:entry:publish">
                              <Popconfirm title="发布该条目？" onConfirm={async () => {
                                await knowledgeApi.publishEntry(row.id); after('已发布');
                                loadEntries(page);
                              }}>
                                <a>发布</a>
                              </Popconfirm>
                            </Permission>
                          )}
                          {row.status === 'published' && (
                            <Permission required="knowledge:entry:publish">
                              <Popconfirm title="归档该条目？" onConfirm={async () => {
                                await knowledgeApi.archiveEntry(row.id); after('已归档');
                                loadEntries(page);
                              }}>
                                <a>归档</a>
                              </Popconfirm>
                            </Permission>
                          )}
                          <Permission required="knowledge:entry:manage">
                            <Popconfirm title="删除该条目？" onConfirm={async () => {
                              await knowledgeApi.deleteEntry(row.id); after('已删除');
                              loadEntries(1);
                            }}>
                              <a>删除</a>
                            </Popconfirm>
                          </Permission>
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'categories', label: '知识分类',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Permission required="knowledge:category:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => openCategory()}>
                      新建分类
                    </Button>
                  </Permission>
                </Space>
                <Table
                  size="small" rowKey="id" dataSource={categories} pagination={false}
                  columns={[
                    { title: '编码', dataIndex: 'code', width: 130 },
                    { title: '名称', dataIndex: 'name' },
                    { title: '上级', dataIndex: 'parent_name', render: (v: string) => v || '-' },
                    { title: '条目数', dataIndex: 'entry_count', width: 90 },
                    { title: '排序', dataIndex: 'sort_order', width: 80 },
                    { title: '说明', dataIndex: 'description' },
                    {
                      title: '操作', width: 130, render: (_: any, row: any) => (
                        <Space>
                          <Permission required="knowledge:category:manage">
                            <a onClick={() => openCategory(row)}>编辑</a>
                          </Permission>
                          <Permission required="knowledge:category:manage">
                            <Popconfirm title="删除该分类？" onConfirm={async () => {
                              try {
                                await knowledgeApi.deleteCategory(row.id);
                                after('已删除'); loadCategories();
                              } catch (e: any) { message.error(e?.message || '删除失败'); }
                            }}>
                              <a>删除</a>
                            </Popconfirm>
                          </Permission>
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'config', label: '检索配置',
            children: (
              <>
                <Space align="start" size="large" style={{ width: '100%' }} wrap>
                  <div style={{ minWidth: 360 }}>
                    <Typography.Title level={5}>同义词组</Typography.Title>
                    <Form form={synonymForm} layout="inline" style={{ marginBottom: 8 }}
                          onFinish={async (values) => {
                            try {
                              await knowledgeApi.createSynonym(values);
                              synonymForm.resetFields(); after('已保存'); loadConfig();
                            } catch (e: any) { message.error(e?.message || '保存失败'); }
                          }}>
                      <Form.Item name="term" rules={[{ required: true }]}>
                        <Input placeholder="词" style={{ width: 100 }} />
                      </Form.Item>
                      <Form.Item name="synonyms" rules={[{ required: true }]}>
                        <Input placeholder="同义词，逗号分隔" style={{ width: 180 }} />
                      </Form.Item>
                      <Button htmlType="submit">添加</Button>
                    </Form>
                    <Table
                      size="small" rowKey="id" dataSource={synonyms} pagination={false}
                      columns={[
                        { title: '词', dataIndex: 'term', width: 120 },
                        { title: '同义词', dataIndex: 'synonyms' },
                        {
                          title: '操作', width: 70, render: (_: any, row: any) => (
                            <Permission required="knowledge:config:manage">
                              <Popconfirm title="删除？" onConfirm={async () => {
                                await knowledgeApi.deleteSynonym(row.id);
                                after('已删除'); loadConfig();
                              }}>
                                <a>删除</a>
                              </Popconfirm>
                            </Permission>
                          ),
                        },
                      ]}
                    />
                  </div>
                  <div style={{ minWidth: 360 }}>
                    <Typography.Title level={5}>停用词</Typography.Title>
                    <Form form={stopwordForm} layout="inline" style={{ marginBottom: 8 }}
                          onFinish={async (values) => {
                            try {
                              await knowledgeApi.createStopword(values);
                              stopwordForm.resetFields(); after('已保存'); loadConfig();
                            } catch (e: any) { message.error(e?.message || '保存失败'); }
                          }}>
                      <Form.Item name="word" rules={[{ required: true }]}>
                        <Input placeholder="停用词" style={{ width: 160 }} />
                      </Form.Item>
                      <Button htmlType="submit">添加</Button>
                    </Form>
                    <Table
                      size="small" rowKey="id" dataSource={stopwords} pagination={false}
                      columns={[
                        { title: '停用词', dataIndex: 'word' },
                        {
                          title: '操作', width: 70, render: (_: any, row: any) => (
                            <Permission required="knowledge:config:manage">
                              <Popconfirm title="删除？" onConfirm={async () => {
                                await knowledgeApi.deleteStopword(row.id);
                                after('已删除'); loadConfig();
                              }}>
                                <a>删除</a>
                              </Popconfirm>
                            </Permission>
                          ),
                        },
                      ]}
                    />
                  </div>
                </Space>
              </>
            ),
          },
        ]}
      />

      <Modal title={entryEdit ? '编辑知识条目' : '新建知识条目'} open={entryModal}
             onCancel={() => setEntryModal(false)} onOk={saveEntry} destroyOnClose width={700}>
        <Form form={entryForm} layout="vertical">
          <Form.Item name="title" label="标题" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Space size="middle">
            <Form.Item name="category_id" label="分类">
              <Select allowClear style={{ width: 220 }} options={categoryOptions} />
            </Form.Item>
            <Form.Item name="entry_type" label="类型" rules={[{ required: true }]}>
              <Select style={{ width: 160 }} options={ENTRY_TYPES} />
            </Form.Item>
          </Space>
          <Form.Item name="tags" label="标签（逗号分隔）"><Input /></Form.Item>
          <Form.Item name="content" label="正文">
            <Input.TextArea rows={8} />
          </Form.Item>
          <Form.Item name="source_url" label="来源链接"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title={categoryEdit ? '编辑分类' : '新建分类'} open={categoryModal}
             onCancel={() => setCategoryModal(false)} onOk={saveCategory} destroyOnClose>
        <Form form={categoryForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!categoryEdit} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="parent_id" label="上级分类">
            <Select allowClear options={categoryOptions} />
          </Form.Item>
          <Form.Item name="sort_order" label="排序"><Input type="number" /></Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={detail ? `${detail.code} ${detail.title}` : '知识条目'}
        open={!!detail} width={680} onClose={() => setDetail(null)}
      >
        {detail && (
          <>
            <Space style={{ marginBottom: 12 }} wrap>
              <Tag color={STATUS[detail.status]?.color}>{STATUS[detail.status]?.text}</Tag>
              <Tag>{detail.entry_type_display}</Tag>
              {detail.category_name && <Tag color="blue">{detail.category_name}</Tag>}
              <span>阅读 {detail.view_count}</span>
            </Space>
            <Typography.Paragraph style={{ whiteSpace: 'pre-wrap' }}>
              {detail.content || '（无正文）'}
            </Typography.Paragraph>
            <Typography.Title level={5}>评论</Typography.Title>
            <Form form={commentForm} layout="inline" style={{ marginBottom: 12 }}
                  onFinish={addComment}>
              <Form.Item name="body" rules={[{ required: true }]}>
                <Input placeholder="评论内容" style={{ width: 320 }} />
              </Form.Item>
              <Button htmlType="submit">添加</Button>
            </Form>
            <Table
              size="small" rowKey="id" pagination={false}
              dataSource={detail.comments || []}
              columns={[
                { title: '时间', dataIndex: 'created_at', width: 140,
                  render: (v: string) => dayjs(v).format('MM-DD HH:mm') },
                { title: '评论', dataIndex: 'body' },
                { title: '人员', dataIndex: 'created_by_name', width: 90 },
                { title: '可见', dataIndex: 'is_internal', width: 80,
                  render: (v: boolean) => (v ? <Tag>内部</Tag> : <Tag color="blue">公开</Tag>) },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default KnowledgeCenter;
