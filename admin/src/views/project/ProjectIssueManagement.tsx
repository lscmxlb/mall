import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Drawer, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Table, message,
} from 'antd';
import {
  CheckCircleOutlined, DeleteOutlined, EditOutlined, EyeOutlined, PlusOutlined,
  ReloadOutlined, RollbackOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { money } from '../../components/m3/common';
import { DocStatusTag, SkuSelect, useWarehouses } from '../../views/warehouse/common';
import { projectApi, projectIssueApi } from '../../services/api';

const DOC_STATUS_OPTIONS = [
  { label: '草稿', value: 'DR' },
  { label: '已完成', value: 'CO' },
  { label: '已作废', value: 'VO' },
  { label: '已冲销', value: 'RE' },
];

const ProjectIssueManagement: React.FC = () => {
  const warehouses = useWarehouses();

  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [projects, setProjects] = useState<any[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();
  const [phases, setPhases] = useState<any[]>([]);

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await projectIssueApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载领料单失败');
    } finally {
      setLoading(false);
    }
  };

  const loadProjects = async () => {
    try {
      const res = await projectApi.list({ page_size: 200, status: 'active' });
      setProjects(res.data?.results || []);
    } catch {
      setProjects([]);
    }
  };

  useEffect(() => {
    load(1);
    loadProjects();
  }, []);

  const loadPhases = async (projectId?: number) => {
    if (!projectId) {
      setPhases([]);
      return;
    }
    try {
      const res = await projectApi.detail(projectId);
      setPhases(res.data?.phases || []);
    } catch {
      setPhases([]);
    }
  };

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({
      doc_date: dayjs(),
      lines: [{ quantity: 1 }],
    });
    setPhases([]);
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await projectIssueApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        project_id: data.project,
        warehouse_id: data.warehouse,
        doc_date: data.doc_date ? dayjs(data.doc_date) : undefined,
        phase_id: data.phase || undefined,
        task_id: data.task || undefined,
        description: data.description,
        lines: (data.lines || []).map((l: any) => ({
          sku_id: l.sku,
          quantity: Number(l.quantity),
          description: l.description,
        })),
      });
      loadPhases(data.project);
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载领料单失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      project_id: values.project_id,
      warehouse_id: values.warehouse_id,
      doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : null,
      phase_id: values.phase_id || null,
      task_id: values.task_id || null,
      description: values.description || '',
      lines: (values.lines || []).map((it: any) => ({
        sku_id: it.sku_id,
        quantity: it.quantity,
        description: it.description || '',
      })),
    };
    try {
      if (editing) {
        await projectIssueApi.update(editing.id, payload);
        message.success('领料单已更新');
      } else {
        await projectIssueApi.create(payload);
        message.success('领料单已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doComplete = async (record: any) => {
    try {
      await projectIssueApi.complete(record.id);
      message.success('领料已完成，库存已出库并归集项目成本');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '完成失败');
    }
  };

  const doVoid = async (record: any) => {
    try {
      await projectIssueApi.void(record.id);
      message.success(record.doc_status === 'CO' ? '已冲销，库存已回补' : '已作废');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await projectIssueApi.remove(record.id);
      message.success('领料单已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await projectIssueApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>项目领料</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            仅进行中的项目可领料；完成时按出库成本归集合同履约成本并生成库存移动
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="project:issue:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增领料</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="搜索单号/项目"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 180 }}
          placeholder="项目"
          showSearch
          optionFilterProp="label"
          value={filters.project_id}
          options={projects.map((p: any) => ({ label: `${p.code} ${p.name}`, value: p.id }))}
          onChange={(v) => { const next = { ...filters, project_id: v }; setFilters(next); load(1, next); }}
        />
        <Select
          allowClear
          style={{ width: 130 }}
          placeholder="单据状态"
          value={filters.doc_status}
          options={DOC_STATUS_OPTIONS}
          onChange={(v) => { const next = { ...filters, doc_status: v }; setFilters(next); load(1, next); }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '领料单号', dataIndex: 'doc_no', width: 160 },
          {
            title: '项目', key: 'project', width: 220,
            render: (_: any, r: any) => `${r.project_code || ''} ${r.project_name || ''}`.trim() || '-',
          },
          { title: '仓库', dataIndex: 'warehouse_name', width: 130 },
          { title: '领料日期', dataIndex: 'doc_date', width: 110 },
          {
            title: '单据状态', dataIndex: 'doc_status', width: 100,
            render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
          },
          { title: '过账', dataIndex: 'posted_display', width: 90, render: (v: string) => v || '-' },
          { title: '行数', dataIndex: 'line_count', width: 70, render: (v: any) => v ?? '-' },
          { title: '成本金额', dataIndex: 'total_cost', width: 130, render: (v: any) => money(v) },
          {
            title: '操作', key: 'action', width: 300,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.doc_status === 'DR' && (
                  <Permission required="project:issue:update">
                    <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                )}
                {record.doc_status === 'DR' && (
                  <Permission required="project:issue:status">
                    <Popconfirm title="完成领料？将出库并归集项目成本" onConfirm={() => doComplete(record)}>
                      <Button type="link" size="small" icon={<CheckCircleOutlined />}>完成</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['DR', 'CO'].includes(record.doc_status) && (
                  <Permission required="project:issue:status">
                    <Popconfirm
                      title={record.doc_status === 'CO' ? '冲销该领料单？库存将回补' : '作废该领料单？'}
                      onConfirm={() => doVoid(record)}
                    >
                      <Button type="link" size="small" icon={<RollbackOutlined />}>
                        {record.doc_status === 'CO' ? '冲销' : '作废'}
                      </Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.doc_status === 'DR' && (
                  <Permission required="project:issue:delete">
                    <Popconfirm title="删除该领料单？" onConfirm={() => doRemove(record)}>
                      <Button type="link" size="small" danger icon={<DeleteOutlined />}>删除</Button>
                    </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title={editing ? '编辑领料单' : '新增领料单'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={980}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0 12px' }}>
            <Form.Item
              name="project_id"
              label="项目"
              rules={[{ required: true, message: '请选择项目' }]}
            >
              <Select
                showSearch
                optionFilterProp="label"
                options={projects.map((p: any) => ({ label: `${p.code} ${p.name}`, value: p.id }))}
                onChange={(v) => {
                  form.setFieldValue('phase_id', undefined);
                  form.setFieldValue('task_id', undefined);
                  loadPhases(v);
                }}
              />
            </Form.Item>
            <Form.Item
              name="warehouse_id"
              label="领料仓库"
              rules={[{ required: true, message: '请选择仓库' }]}
            >
              <Select
                showSearch
                optionFilterProp="label"
                options={warehouses.map((w: any) => ({ label: w.name, value: w.id }))}
              />
            </Form.Item>
            <Form.Item name="doc_date" label="领料日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="phase_id" label="阶段">
              <Select
                allowClear
                options={phases.map((p: any) => ({ label: p.name, value: p.id }))}
              />
            </Form.Item>
            <Form.Item name="description" label="备注">
              <Input />
            </Form.Item>
          </div>

          <Form.List name="lines">
            {(fields, { add, remove }) => (
              <div>
                <div style={{ marginBottom: 8, fontWeight: 500 }}>领料明细</div>
                <Table
                  dataSource={fields}
                  rowKey="key"
                  pagination={false}
                  size="small"
                  columns={[
                    {
                      title: 'SKU', key: 'sku',
                      render: (_: any, field: any) => (
                        <Form.Item
                          name={[field.name, 'sku_id']}
                          rules={[{ required: true, message: '请选择 SKU' }]}
                          style={{ marginBottom: 0 }}
                        >
                          <SkuSelect />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '数量', key: 'quantity', width: 130,
                      render: (_: any, field: any) => (
                        <Form.Item
                          name={[field.name, 'quantity']}
                          rules={[{ required: true, message: '请填写数量' }]}
                          style={{ marginBottom: 0 }}
                        >
                          <InputNumber min={1} precision={0} style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '用途说明', key: 'description',
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'description']} style={{ marginBottom: 0 }}>
                          <Input />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '', key: 'op', width: 60,
                      render: (_: any, field: any) => (
                        <Button type="link" danger onClick={() => remove(field.name)}>删除</Button>
                      ),
                    },
                  ]}
                />
                <Button
                  type="dashed"
                  block
                  style={{ marginTop: 8 }}
                  onClick={() => add({ quantity: 1 })}
                >
                  + 添加领料明细
                </Button>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={`项目领料 ${detail?.doc_no || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={820}
      >
        {detail && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 16 }}>
              <div>项目：{detail.project_code} {detail.project_name}</div>
              <div>仓库：{detail.warehouse_name || '-'}</div>
              <div>领料日期：{detail.doc_date || '-'}</div>
              <div>单据状态：<DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></div>
              <div>过账状态：{detail.posted_display || '-'}</div>
              <div>成本金额：{money(detail.total_cost)}</div>
              <div>阶段：{detail.phase_name || '-'}</div>
              <div>任务：{detail.task_name || '-'}</div>
              <div>制单人：{detail.created_by_name || '-'}</div>
              <div>备注：{detail.description || '-'}</div>
              {detail.posting_note && <div style={{ gridColumn: '1 / -1' }}>过账备注：{detail.posting_note}</div>}
            </div>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              columns={[
                { title: 'SKU', dataIndex: 'sku_code', width: 130 },
                { title: '商品', dataIndex: 'product_title' },
                { title: '数量', dataIndex: 'quantity', width: 90 },
                { title: '单位成本', dataIndex: 'unit_cost', width: 120, render: (v: any) => money(v) },
                { title: '金额', dataIndex: 'amount', width: 130, render: (v: any) => money(v) },
                { title: '说明', dataIndex: 'description', render: (v: string) => v || '-' },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default ProjectIssueManagement;
