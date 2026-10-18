import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Alert, Button, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, Tooltip,
  message,
} from 'antd';
import {
  CopyOutlined, DeleteOutlined, EditOutlined, EyeOutlined, PlusOutlined, CloudUploadOutlined,
  StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { diyApi } from '../../services/api';
import { hasPermissionKey } from '../../utils/permissions';
import { PAGE_TYPE_OPTIONS, type DiyPage } from './types';
import { diyPreviewUrl } from './utils';

const STATUS_META: Record<string, { color: string; text: string }> = {
  draft: { color: 'default', text: '草稿' },
  published: { color: 'success', text: '已发布' },
  offline: { color: 'error', text: '已下线' },
};

const DiyPageList: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<DiyPage[]>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();

  const canCreate = hasPermissionKey('core:diy_page:create');
  const canUpdate = hasPermissionKey('core:diy_page:update');
  const canDelete = hasPermissionKey('core:diy_page:delete');
  const canPublish = hasPermissionKey('core:diy_page:publish');

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await diyApi.list();
      setData(res.data?.results || []);
    } catch (err: any) {
      message.error(err?.message || '获取页面列表失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreate = async (values: any) => {
    setCreating(true);
    try {
      const res = await diyApi.create({
        name: values.name,
        page_code: values.page_code,
        page_type: values.page_type,
        sort_order: values.sort_order || 0,
        components: [],
      });
      message.success('页面已创建，开始设计吧');
      setModalOpen(false);
      form.resetFields();
      navigate(`/diy-pages/${res.data.id}/edit`);
    } catch (err: any) {
      message.error(err?.message || '创建失败');
    } finally {
      setCreating(false);
    }
  };

  const handlePublish = async (record: DiyPage) => {
    try {
      await diyApi.publish(record.id);
      message.success('发布成功');
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '发布失败');
    }
  };

  const handleOffline = async (record: DiyPage) => {
    try {
      await diyApi.offline(record.id);
      message.success('已下线');
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '下线失败');
    }
  };

  const handleDelete = async (record: DiyPage) => {
    try {
      await diyApi.delete(record.id);
      message.success('删除成功');
      fetchData();
    } catch (err: any) {
      message.error(err?.message || '删除失败');
    }
  };

  const handlePreview = (record: DiyPage) => {
    if (record.status !== 'published') {
      message.warning('页面发布后才能在 H5 预览');
      return;
    }
    window.open(diyPreviewUrl(record.page_code), '_blank');
  };

  const handleCopy = async (record: DiyPage) => {
    const url = diyPreviewUrl(record.page_code);
    try {
      await navigator.clipboard.writeText(url);
      message.success(`链接已复制：${url}`);
    } catch {
      message.info(url);
    }
  };

  const columns = [
    {
      title: '页面名称',
      dataIndex: 'name',
      key: 'name',
      render: (name: string, record: DiyPage) => (
        <Button type="link" style={{ padding: 0 }} onClick={() => navigate(`/diy-pages/${record.id}/edit`)}>
          {name}
        </Button>
      ),
    },
    {
      title: '页面标识',
      dataIndex: 'page_code',
      key: 'page_code',
      width: 160,
      render: (code: string) => <Tag>{code}</Tag>,
    },
    {
      title: '类型',
      dataIndex: 'page_type_display',
      key: 'page_type_display',
      width: 110,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status: string) => {
        const meta = STATUS_META[status] || { color: 'default', text: status };
        return <Tag color={meta.color}>{meta.text}</Tag>;
      },
    },
    {
      title: '区块（草稿/线上）',
      key: 'components',
      width: 150,
      render: (_: any, record: DiyPage) => (
        <span>
          {record.component_count ?? 0} / {record.published_component_count ?? 0}
        </span>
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
      title: 'H5 地址',
      key: 'url',
      width: 220,
      render: (_: any, record: DiyPage) => (
        <Space size={4}>
          <Tooltip title={diyPreviewUrl(record.page_code)}>
            <span style={{ color: '#888', fontSize: 12 }}>/diy/{record.page_code}</span>
          </Tooltip>
          <Button size="small" type="text" icon={<CopyOutlined />} onClick={() => handleCopy(record)} />
        </Space>
      ),
    },
    {
      title: '操作',
      key: 'action',
      width: 300,
      render: (_: any, record: DiyPage) => (
        <Space size={4} wrap>
          {canUpdate && (
            <Button
              size="small"
              icon={<EditOutlined />}
              onClick={() => navigate(`/diy-pages/${record.id}/edit`)}
            >
              设计
            </Button>
          )}
          <Button size="small" icon={<EyeOutlined />} onClick={() => handlePreview(record)}>
            预览
          </Button>
          {canPublish && record.status !== 'published' && (
            <Button size="small" icon={<CloudUploadOutlined />} onClick={() => handlePublish(record)}>
              发布
            </Button>
          )}
          {canPublish && record.status === 'published' && (
            <Popconfirm title="确认下线该页面？" onConfirm={() => handleOffline(record)}>
              <Button size="small" danger icon={<StopOutlined />}>
                下线
              </Button>
            </Popconfirm>
          )}
          {canDelete && (
            <Popconfirm title="确认删除该页面？" description="删除后不可恢复" onConfirm={() => handleDelete(record)}>
              <Button size="small" danger icon={<DeleteOutlined />}>
                删除
              </Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>DIY 页面</h2>
        {canCreate && (
          <Button type="primary" icon={<PlusOutlined />} onClick={() => setModalOpen(true)}>
            新建页面
          </Button>
        )}
      </div>

      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="用区块搭建独立活动页，发布后通过 /diy/<页面标识> 在 H5 访问；草稿修改不会影响线上页面，需重新发布生效。"
      />

      <Table
        rowKey="id"
        columns={columns}
        dataSource={data}
        loading={loading}
        pagination={{ pageSize: 10, hideOnSinglePage: true }}
      />

      <Modal
        title="新建 DIY 页面"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={creating}
        destroyOnClose
      >
        <Form
          form={form}
          layout="vertical"
          initialValues={{ page_type: 'activity', sort_order: 0 }}
          onFinish={handleCreate}
        >
          <Form.Item
            name="name"
            label="页面名称"
            rules={[{ required: true, message: '请输入页面名称' }]}
          >
            <Input maxLength={100} placeholder="如：双十一活动页" />
          </Form.Item>
          <Form.Item
            name="page_code"
            label="页面标识"
            rules={[
              { required: true, message: '请输入页面标识' },
              {
                pattern: /^[a-zA-Z][a-zA-Z0-9_-]{1,49}$/,
                message: '以字母开头，仅含字母/数字/下划线/中划线，长度 2-50',
              },
            ]}
            extra="发布后的访问地址：/diy/<页面标识>"
          >
            <Input placeholder="如：double11" />
          </Form.Item>
          <Form.Item name="page_type" label="页面类型" rules={[{ required: true }]}>
            <Select options={PAGE_TYPE_OPTIONS} />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber min={0} max={9999} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default DiyPageList;
