import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Alert, Button, Drawer, Form, Input, Modal, Popconfirm, Select, Space, Table, Tag, Tooltip, message,
} from 'antd';
import {
  CopyOutlined, DeleteOutlined, EditOutlined, EyeOutlined, PlusOutlined, StopOutlined,
  CloudUploadOutlined, InboxOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { formApi } from '../../services/api';
import { useI18n } from '../../i18n';
import { FORM_TYPE_OPTIONS, formPublicUrl, type FormField, type FormRecord } from './formTypes';

const { TextArea } = Input;

const STATUS_META: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  active: { color: 'success', text: '已发布' },
  inactive: { color: 'error', text: '已停用' },
};

function formatValue(field: FormField | undefined, value: any): string {
  if (value === null || value === undefined || value === '') return '-';
  if (field?.type === 'checkbox') return Array.isArray(value) ? value.join('、') : String(value);
  if (field?.type === 'rating') return '★'.repeat(Number(value) || 0);
  return String(value);
}

const FormDesigner: React.FC = () => {
  const navigate = useNavigate();
  const { t } = useI18n();
  const [data, setData] = useState<FormRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState<string | undefined>();
  const [loading, setLoading] = useState(false);

  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [createForm] = Form.useForm();

  const [submissionOpen, setSubmissionOpen] = useState(false);
  const [submissionLoading, setSubmissionLoading] = useState(false);
  const [currentForm, setCurrentForm] = useState<FormRecord | null>(null);
  const [submissions, setSubmissions] = useState<any[]>([]);
  const [submissionTotal, setSubmissionTotal] = useState(0);
  const [submissionPage, setSubmissionPage] = useState(1);
  const [submissionPageSize, setSubmissionPageSize] = useState(10);

  const fetchData = async (
    nextPage = page,
    nextPageSize = pageSize,
    filters: { search?: string; status?: string } = { search, status },
  ) => {
    setLoading(true);
    try {
      const res = await formApi.listForms({
        page: nextPage,
        page_size: nextPageSize,
        search: filters.search,
        status: filters.status,
      });
      setData(res.data?.results || []);
      setTotal(res.data?.count || 0);
    } catch (err: any) {
      message.error(err?.message || '获取表单列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData(1, pageSize, { search: '', status: undefined });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSearch = (value: string) => {
    setSearch(value);
    setPage(1);
    fetchData(1, pageSize, { search: value, status });
  };

  const handleStatusFilter = (value?: string) => {
    setStatus(value);
    setPage(1);
    fetchData(1, pageSize, { search, status: value });
  };

  const handleCreate = async (values: any) => {
    setCreating(true);
    try {
      const res = await formApi.createForm({ ...values, fields: [] });
      message.success('表单已创建，开始设计字段吧');
      setCreateOpen(false);
      createForm.resetFields();
      navigate(`/form-designer/${res.data.id}/edit`);
    } catch (err: any) {
      message.error(err?.message || '创建失败');
    } finally {
      setCreating(false);
    }
  };

  const handleStatus = async (record: FormRecord, next: 'active' | 'inactive') => {
    try {
      await formApi.setFormStatus(record.id, next);
      message.success(next === 'active' ? '已发布' : '已停用');
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '操作失败');
    }
  };

  const handleDelete = async (record: FormRecord) => {
    try {
      await formApi.deleteForm(record.id);
      message.success('删除成功');
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '删除失败');
    }
  };

  const handlePreview = (record: FormRecord) => {
    if (record.status !== 'active') {
      message.warning('表单发布后才能在 H5 填写');
      return;
    }
    window.open(formPublicUrl(record.form_code), '_blank');
  };

  const handleCopy = async (record: FormRecord) => {
    const url = formPublicUrl(record.form_code);
    try {
      await navigator.clipboard.writeText(url);
      message.success(t('链接已复制：{url}', { url }));
    } catch {
      message.info(url);
    }
  };

  const fetchSubmissions = async (record: FormRecord, nextPage: number, nextPageSize: number) => {
    setSubmissionLoading(true);
    try {
      const res = await formApi.getFormSubmissions(record.id, {
        page: nextPage,
        page_size: nextPageSize,
      });
      setSubmissions(res.data?.results || []);
      setSubmissionTotal(res.data?.count || 0);
      setCurrentForm(res.data?.form ? { ...record, fields: res.data.form.fields || [] } : record);
    } catch (err: any) {
      message.error(err?.message || '获取提交数据失败');
    } finally {
      setSubmissionLoading(false);
    }
  };

  const handleViewSubmissions = (record: FormRecord) => {
    setCurrentForm(record);
    setSubmissionOpen(true);
    setSubmissionPage(1);
    fetchSubmissions(record, 1, submissionPageSize);
  };

  const handleDeleteSubmission = async (id: number) => {
    try {
      await formApi.deleteFormSubmission(id);
      message.success('已删除该条提交');
      if (currentForm) fetchSubmissions(currentForm, submissionPage, submissionPageSize);
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '删除失败');
    }
  };

  const columns = [
    {
      title: '表单名称',
      dataIndex: 'name',
      key: 'name',
      render: (name: string, record: FormRecord) => (
        <Button type="link" style={{ padding: 0 }} onClick={() => navigate(`/form-designer/${record.id}/edit`)}>
          {name}
        </Button>
      ),
    },
    {
      title: '标识',
      dataIndex: 'form_code',
      key: 'form_code',
      width: 160,
      render: (code: string) => <Tag>{code}</Tag>,
    },
    {
      title: '类型',
      dataIndex: 'form_type_display',
      key: 'form_type_display',
      width: 100,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (value: string) => {
        const meta = STATUS_META[value] || { color: 'default', text: value };
        return <Tag color={meta.color}>{meta.text}</Tag>;
      },
    },
    {
      title: '字段数',
      key: 'field_count',
      width: 80,
      render: (_: any, record: FormRecord) => record.fields?.length || 0,
    },
    {
      title: '提交数',
      dataIndex: 'submit_count',
      key: 'submit_count',
      width: 80,
    },
    {
      title: 'H5 地址',
      key: 'url',
      width: 200,
      render: (_: any, record: FormRecord) => (
        <Space size={4}>
          <Tooltip title={formPublicUrl(record.form_code)}>
            <span style={{ color: '#888', fontSize: 12 }}>/h5/forms/{record.form_code}</span>
          </Tooltip>
          <Button size="small" type="text" icon={<CopyOutlined />} onClick={() => handleCopy(record)} />
        </Space>
      ),
    },
    {
      title: '更新时间',
      dataIndex: 'updated_at',
      key: 'updated_at',
      width: 170,
      render: (value: string) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm') : '-'),
    },
    {
      title: '操作',
      key: 'action',
      width: 330,
      render: (_: any, record: FormRecord) => (
        <Space size={4} wrap>
          <Button size="small" icon={<EditOutlined />} onClick={() => navigate(`/form-designer/${record.id}/edit`)}>
            设计
          </Button>
          <Button size="small" icon={<InboxOutlined />} onClick={() => handleViewSubmissions(record)}>
            提交数据
          </Button>
          <Button size="small" icon={<EyeOutlined />} onClick={() => handlePreview(record)}>
            预览
          </Button>
          {record.status !== 'active' ? (
            <Button size="small" type="primary" ghost icon={<CloudUploadOutlined />} onClick={() => handleStatus(record, 'active')}>
              发布
            </Button>
          ) : (
            <Popconfirm title="停用后 H5 将无法继续填写，确认停用？" onConfirm={() => handleStatus(record, 'inactive')}>
              <Button size="small" danger icon={<StopOutlined />}>
                停用
              </Button>
            </Popconfirm>
          )}
          <Popconfirm
            title="确认删除该表单？"
            description={t('将同时删除 {count} 条提交记录', { count: record.submit_count })}
            onConfirm={() => handleDelete(record)}
          >
            <Button size="small" danger icon={<DeleteOutlined />}>
              删除
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const submissionColumns: any[] = [
    { title: 'ID', dataIndex: 'id', width: 70 },
    {
      title: '提交用户',
      dataIndex: 'username',
      width: 120,
      render: (value: string) => value || '匿名',
    },
    ...(currentForm?.fields || []).map((field) => ({
      title: field.label,
      key: field.name,
      render: (_: any, record: any) => formatValue(field, record.data?.[field.name]),
    })),
    {
      title: '提交时间',
      dataIndex: 'created_at',
      width: 170,
      render: (value: string) => (value ? dayjs(value).format('YYYY-MM-DD HH:mm:ss') : '-'),
    },
    {
      title: '操作',
      key: 'action',
      width: 80,
      render: (_: any, record: any) => (
        <Popconfirm title="确认删除这条提交？" onConfirm={() => handleDeleteSubmission(record.id)}>
          <Button size="small" danger type="text">
            删除
          </Button>
        </Popconfirm>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>表单设计器</h2>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateOpen(true)}>
          新建表单
        </Button>
      </div>

      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="用字段组件可视化搭建表单，发布后通过 /h5/forms/<标识> 在 H5 填写；提交数据可在后台查看并删除。"
      />

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          placeholder="搜索表单名称 / 标识"
          style={{ width: 240 }}
          onSearch={handleSearch}
        />
        <Select
          allowClear
          placeholder="全部状态"
          style={{ width: 140 }}
          value={status}
          onChange={handleStatusFilter}
          options={[
            { label: '草稿', value: 'draft' },
            { label: '已发布', value: 'active' },
            { label: '已停用', value: 'inactive' },
          ]}
        />
      </Space>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={data}
        loading={loading}
        scroll={{ x: 1200 }}
        pagination={{
          current: page,
          pageSize,
          total,
          showSizeChanger: true,
          showTotal: (value) => t('共 {total} 个表单', { total: value }),
          onChange: (nextPage, nextPageSize) => {
            setPage(nextPage);
            setPageSize(nextPageSize);
            fetchData(nextPage, nextPageSize);
          },
        }}
      />

      <Modal
        title="新建表单"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={() => createForm.submit()}
        confirmLoading={creating}
        destroyOnClose
      >
        <Form
          form={createForm}
          layout="vertical"
          initialValues={{ form_type: 'custom' }}
          onFinish={handleCreate}
        >
          <Form.Item name="name" label="表单名称" rules={[{ required: true, message: '请输入表单名称' }]}>
            <Input maxLength={100} placeholder="如：2026 年用户满意度调查" />
          </Form.Item>
          <Form.Item
            name="form_code"
            label="表单标识"
            rules={[
              { required: true, message: '请输入表单标识' },
              {
                pattern: /^[A-Za-z][A-Za-z0-9_-]{1,49}$/,
                message: '以字母开头，仅含字母/数字/下划线/中划线，长度 2-50',
              },
            ]}
            extra="H5 访问地址：/h5/forms/<表单标识>，发布后不建议修改"
          >
            <Input placeholder="如：satisfaction_2026" />
          </Form.Item>
          <Form.Item name="form_type" label="表单类型" rules={[{ required: true }]}>
            <Select options={FORM_TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="description" label="表单描述">
            <TextArea rows={2} placeholder="展示在 H5 表单顶部" />
          </Form.Item>
        </Form>
      </Modal>

      <Drawer
        title={t('提交数据 - {name}', { name: currentForm?.name || '' })}
        open={submissionOpen}
        onClose={() => setSubmissionOpen(false)}
        width={Math.min(1100, window.innerWidth - 80)}
      >
        <Table
          rowKey="id"
          size="small"
          columns={submissionColumns}
          dataSource={submissions}
          loading={submissionLoading}
          scroll={{ x: 'max-content' }}
          pagination={{
            current: submissionPage,
            pageSize: submissionPageSize,
            total: submissionTotal,
            onChange: (nextPage, nextPageSize) => {
              setSubmissionPage(nextPage);
              setSubmissionPageSize(nextPageSize);
              if (currentForm) fetchSubmissions(currentForm, nextPage, nextPageSize);
            },
          }}
          locale={{ emptyText: '暂无提交数据' }}
        />
      </Drawer>
    </div>
  );
};

export default FormDesigner;
