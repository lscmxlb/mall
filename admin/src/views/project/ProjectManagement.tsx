import React, { useEffect, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Drawer, Form, Input, InputNumber, Modal,
  Popconfirm, Select, Space, Table, Tabs, message,
} from 'antd';
import {
  CheckCircleOutlined, DeleteOutlined, EditOutlined, EyeOutlined, PlusOutlined,
  PlayCircleOutlined, ReloadOutlined, StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { StatusTag, money, usePartners, useUsers } from '../../components/m3/common';
import { projectApi } from '../../services/api';

const TYPE_OPTIONS = [
  { label: '按工时材料计费', value: 'time_material' },
  { label: '固定总价', value: 'fixed_price' },
  { label: '内部项目', value: 'internal' },
];

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '进行中', value: 'active' },
  { label: '已完成', value: 'completed' },
  { label: '已取消', value: 'cancelled' },
];

const LINE_TYPE_OPTIONS = [
  { label: '预算', value: 'budget' },
  { label: '收入', value: 'revenue' },
  { label: '成本', value: 'cost' },
];

const ProjectManagement: React.FC = () => {
  const partners = usePartners();
  const users = useUsers();

  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form] = Form.useForm();

  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<any>(null);
  const [summary, setSummary] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [phaseModalOpen, setPhaseModalOpen] = useState(false);
  const [phaseForm] = Form.useForm();
  const [taskModalOpen, setTaskModalOpen] = useState(false);
  const [taskForm] = Form.useForm();
  const [lineModalOpen, setLineModalOpen] = useState(false);
  const [lineForm] = Form.useForm();

  const load = async (p = 1, f = filters, q = keyword) => {
    setLoading(true);
    try {
      const params: Record<string, any> = { page: p, page_size: 20, ...f };
      if (q.trim()) params.q = q.trim();
      const res = await projectApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载项目失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(1); }, []);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ project_type: 'time_material', contract_amount: 0 });
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await projectApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        name: data.name,
        partner_id: data.partner,
        project_type: data.project_type,
        manager_id: data.manager,
        start_date: data.start_date ? dayjs(data.start_date) : undefined,
        end_date: data.end_date ? dayjs(data.end_date) : undefined,
        contract_amount: Number(data.contract_amount || 0),
        note: data.note,
      });
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载项目失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      name: values.name,
      partner_id: values.partner_id || null,
      project_type: values.project_type,
      manager_id: values.manager_id || null,
      start_date: values.start_date ? dayjs(values.start_date).format('YYYY-MM-DD') : null,
      end_date: values.end_date ? dayjs(values.end_date).format('YYYY-MM-DD') : null,
      contract_amount: values.contract_amount || 0,
      note: values.note || '',
    };
    try {
      if (editing) {
        await projectApi.update(editing.id, payload);
        message.success('项目已更新');
      } else {
        await projectApi.create(payload);
        message.success('项目已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
      if (editing && detailOpen) reloadDetail(editing.id);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doAction = async (record: any, action: 'activate' | 'complete' | 'cancel') => {
    try {
      await projectApi[action](record.id);
      message.success(action === 'activate' ? '项目已启动' : action === 'complete' ? '项目已完成' : '项目已取消');
      load(page);
      if (detail?.id === record.id) reloadDetail(record.id);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await projectApi.remove(record.id);
      message.success('项目已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const reloadDetail = async (id: number) => {
    setDetailLoading(true);
    try {
      const [d, s] = await Promise.all([projectApi.detail(id), projectApi.summary(id)]);
      setDetail(d.data);
      setSummary(s.data);
    } catch (e: any) {
      message.error(e?.message || '加载项目详情失败');
    } finally {
      setDetailLoading(false);
    }
  };

  const openDetail = (record: any) => {
    setDetailOpen(true);
    setDetail(null);
    setSummary(null);
    reloadDetail(record.id);
  };

  const submitPhase = async () => {
    const values = await phaseForm.validateFields();
    try {
      await projectApi.addPhase(detail.id, {
        name: values.name,
        sequence: values.sequence ?? 10,
        planned_start: values.planned_start ? dayjs(values.planned_start).format('YYYY-MM-DD') : null,
        planned_end: values.planned_end ? dayjs(values.planned_end).format('YYYY-MM-DD') : null,
        note: values.note || '',
      });
      message.success('阶段已添加');
      setPhaseModalOpen(false);
      reloadDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '添加阶段失败');
    }
  };

  const submitTask = async () => {
    const values = await taskForm.validateFields();
    try {
      await projectApi.addTask(values.phase_id, {
        name: values.name,
        sequence: values.sequence ?? 10,
        assignee_id: values.assignee_id || null,
        planned_hours: values.planned_hours || 0,
        note: values.note || '',
      });
      message.success('任务已添加');
      setTaskModalOpen(false);
      reloadDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '添加任务失败');
    }
  };

  const submitLine = async () => {
    const values = await lineForm.validateFields();
    try {
      await projectApi.addLine(detail.id, {
        name: values.name,
        line_type: values.line_type,
        phase_id: values.phase_id || null,
        quantity: values.quantity || 0,
        planned_amount: values.planned_amount || 0,
        note: values.note || '',
      });
      message.success('计划行已添加');
      setLineModalOpen(false);
      reloadDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '添加计划行失败');
    }
  };

  const removePhase = async (phase: any) => {
    try {
      await projectApi.removePhase(phase.id);
      message.success('阶段已删除');
      reloadDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '删除阶段失败');
    }
  };

  const removeTask = async (task: any) => {
    try {
      await projectApi.removeTask(task.id);
      message.success('任务已删除');
      reloadDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '删除任务失败');
    }
  };

  const removeLine = async (line: any) => {
    try {
      await projectApi.removeLine(line.id);
      message.success('计划行已删除');
      reloadDetail(detail.id);
    } catch (e: any) {
      message.error(e?.message || '删除计划行失败');
    }
  };

  const phaseOptions = (detail?.phases || []).map((p: any) => ({ label: p.name, value: p.id }));

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>项目</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            项目启动后可领料与登记工时费用；领料按出库成本、工时按费率归集合同履约成本
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="project:project:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增项目</Button>
          </Permission>
        </Space>
      </div>

      <Space style={{ marginBottom: 16 }} wrap>
        <Input.Search
          allowClear
          style={{ width: 220 }}
          placeholder="搜索项目编码/名称"
          value={keyword}
          onChange={(e) => setKeyword(e.target.value)}
          onSearch={() => load(1)}
        />
        <Select
          allowClear
          style={{ width: 140 }}
          placeholder="状态"
          value={filters.status}
          options={STATUS_OPTIONS}
          onChange={(v) => { const next = { ...filters, status: v }; setFilters(next); load(1, next); }}
        />
        <Select
          allowClear
          style={{ width: 160 }}
          placeholder="项目类型"
          value={filters.project_type}
          options={TYPE_OPTIONS}
          onChange={(v) => { const next = { ...filters, project_type: v }; setFilters(next); load(1, next); }}
        />
      </Space>

      <Table
        rowKey="id"
        loading={loading}
        dataSource={rows}
        size="middle"
        pagination={{ current: page, pageSize: 20, total: count, showSizeChanger: false, onChange: (p) => load(p) }}
        columns={[
          { title: '项目编码', dataIndex: 'code', width: 140 },
          { title: '项目名称', dataIndex: 'name' },
          { title: '客户', dataIndex: 'partner_name', width: 150, render: (v: string) => v || '-' },
          { title: '类型', dataIndex: 'project_type_display', width: 130 },
          { title: '负责人', dataIndex: 'manager_name', width: 100, render: (v: string) => v || '-' },
          {
            title: '状态', dataIndex: 'status', width: 100,
            render: (v: string, r: any) => <StatusTag status={v} display={r.status_display} />,
          },
          { title: '合同额', dataIndex: 'contract_amount', width: 130, render: (v: any) => money(v) },
          { title: '已归集成本', dataIndex: 'total_cost', width: 130, render: (v: any) => money(v) },
          { title: '毛利', dataIndex: 'margin', width: 120, render: (v: any) => money(v) },
          {
            title: '操作', key: 'action', width: 290,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.status === 'draft' && (
                  <Permission required="project:project:update">
                    <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                )}
                {record.status === 'draft' && (
                  <Permission required="project:project:status">
                    <Popconfirm title="启动该项目？" onConfirm={() => doAction(record, 'activate')}>
                      <Button type="link" size="small" icon={<PlayCircleOutlined />}>启动</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.status === 'active' && (
                  <Permission required="project:project:status">
                    <Popconfirm title="完成项目？需先处理未完成的领料与工时费用" onConfirm={() => doAction(record, 'complete')}>
                      <Button type="link" size="small" icon={<CheckCircleOutlined />}>完成</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['draft', 'active'].includes(record.status) && (
                  <Permission required="project:project:status">
                    <Popconfirm title="取消该项目？" onConfirm={() => doAction(record, 'cancel')}>
                      <Button type="link" size="small" icon={<StopOutlined />}>取消</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.status === 'draft' && (
                  <Permission required="project:project:delete">
                    <Popconfirm title="删除该项目？" onConfirm={() => doRemove(record)}>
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
        title={editing ? '编辑项目' : '新增项目'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={760}
        destroyOnClose
      >
        <Form form={form} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item
              name="name"
              label="项目名称"
              rules={[{ required: true, message: '请填写项目名称' }]}
            >
              <Input />
            </Form.Item>
            <Form.Item name="partner_id" label="客户">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={partners.map((p: any) => ({ label: p.name, value: p.id }))}
              />
            </Form.Item>
            <Form.Item name="project_type" label="项目类型">
              <Select options={TYPE_OPTIONS} />
            </Form.Item>
            <Form.Item name="manager_id" label="负责人">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={users.map((u: any) => ({
                  label: u.full_name || u.username, value: u.id,
                }))}
              />
            </Form.Item>
            <Form.Item name="start_date" label="开始日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="end_date" label="结束日期">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="contract_amount" label="合同金额">
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="note" label="备注">
              <Input />
            </Form.Item>
          </div>
        </Form>
      </Modal>

      <Drawer
        title={`项目 ${detail?.code || ''} ${detail?.name || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={980}
      >
        {detail && (
          <Tabs
            items={[
              {
                key: 'overview',
                label: '概览',
                children: (
                  <>
                    <Descriptions bordered size="small" column={3} style={{ marginBottom: 16 }}>
                      <Descriptions.Item label="状态">
                        <StatusTag status={detail.status} display={detail.status_display} />
                      </Descriptions.Item>
                      <Descriptions.Item label="类型">{detail.project_type_display}</Descriptions.Item>
                      <Descriptions.Item label="负责人">{detail.manager_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="客户">{detail.partner_name || '-'}</Descriptions.Item>
                      <Descriptions.Item label="开始">{detail.start_date || '-'}</Descriptions.Item>
                      <Descriptions.Item label="结束">{detail.end_date || '-'}</Descriptions.Item>
                      <Descriptions.Item label="合同额">{money(detail.contract_amount)}</Descriptions.Item>
                      <Descriptions.Item label="材料成本">{money(summary?.material_cost)}</Descriptions.Item>
                      <Descriptions.Item label="工时成本">{money(summary?.labor_cost)}</Descriptions.Item>
                      <Descriptions.Item label="计划金额">{money(summary?.planned_amount)}</Descriptions.Item>
                      <Descriptions.Item label="已归集成本">{money(summary?.total_cost)}</Descriptions.Item>
                      <Descriptions.Item label="毛利">{money(summary?.margin)}</Descriptions.Item>
                      <Descriptions.Item label="领料单数">{summary?.issue_count ?? '-'}</Descriptions.Item>
                      <Descriptions.Item label="工时费用单数">{summary?.time_expense_count ?? '-'}</Descriptions.Item>
                      <Descriptions.Item label="备注">{detail.note || '-'}</Descriptions.Item>
                    </Descriptions>
                    {summary?.phases?.length > 0 && (
                      <Table
                        rowKey="id"
                        size="small"
                        pagination={false}
                        dataSource={summary.phases}
                        columns={[
                          { title: '阶段', dataIndex: 'name' },
                          { title: '材料成本', dataIndex: 'material_cost', render: (v: any) => money(v) },
                          { title: '工时成本', dataIndex: 'labor_cost', render: (v: any) => money(v) },
                          { title: '合计', dataIndex: 'total_cost', render: (v: any) => money(v) },
                        ]}
                      />
                    )}
                  </>
                ),
              },
              {
                key: 'phases',
                label: '阶段与任务',
                children: (
                  <>
                    <Space style={{ marginBottom: 12 }}>
                      <Permission required="project:project:update">
                        <Button
                          type="primary"
                          icon={<PlusOutlined />}
                          onClick={() => {
                            phaseForm.resetFields();
                            phaseForm.setFieldsValue({ sequence: 10 });
                            setPhaseModalOpen(true);
                          }}
                        >
                          新增阶段
                        </Button>
                      </Permission>
                      <Permission required="project:project:update">
                        <Button
                          icon={<PlusOutlined />}
                          disabled={!(detail.phases || []).length}
                          onClick={() => {
                            taskForm.resetFields();
                            taskForm.setFieldsValue({ sequence: 10, planned_hours: 0 });
                            setTaskModalOpen(true);
                          }}
                        >
                          新增任务
                        </Button>
                      </Permission>
                    </Space>
                    <Table
                      rowKey="id"
                      size="small"
                      loading={detailLoading}
                      pagination={false}
                      dataSource={detail.phases || []}
                      columns={[
                        { title: '阶段', dataIndex: 'name' },
                        { title: '顺序', dataIndex: 'sequence', width: 80 },
                        {
                          title: '状态', dataIndex: 'status', width: 100,
                          render: (v: string, r: any) => <StatusTag status={v === 'open' ? 'active' : 'closed'} display={r.status_display} />,
                        },
                        { title: '计划开始', dataIndex: 'planned_start', width: 120, render: (v: string) => v || '-' },
                        { title: '计划结束', dataIndex: 'planned_end', width: 120, render: (v: string) => v || '-' },
                        {
                          title: '任务', key: 'tasks',
                          render: (_: any, r: any) => (
                            <div>
                              {(r.tasks || []).length === 0 && <span style={{ color: '#aaa' }}>暂无任务</span>}
                              {(r.tasks || []).map((t: any) => (
                                <div key={t.id} style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                                  <span>{t.name}</span>
                                  <StatusTag status={t.status === 'done' ? 'completed' : t.status === 'in_progress' ? 'active' : 'draft'} display={t.status_display} />
                                  <span style={{ color: '#888', fontSize: 12 }}>
                                    {t.assignee_name || '-'} / {Number(t.planned_hours || 0)}h
                                  </span>
                                  <Popconfirm title="删除该任务？" onConfirm={() => removeTask(t)}>
                                    <Button type="link" size="small" danger>删除</Button>
                                  </Popconfirm>
                                </div>
                              ))}
                            </div>
                          ),
                        },
                        {
                          title: '操作', key: 'action', width: 90,
                          render: (_: any, r: any) => (
                            <Popconfirm title="删除该阶段？" onConfirm={() => removePhase(r)}>
                              <Button type="link" size="small" danger>删除</Button>
                            </Popconfirm>
                          ),
                        },
                      ]}
                    />
                  </>
                ),
              },
              {
                key: 'lines',
                label: '计划行',
                children: (
                  <>
                    <Space style={{ marginBottom: 12 }}>
                      <Permission required="project:project:update">
                        <Button
                          type="primary"
                          icon={<PlusOutlined />}
                          onClick={() => {
                            lineForm.resetFields();
                            lineForm.setFieldsValue({ line_type: 'budget', quantity: 0, planned_amount: 0 });
                            setLineModalOpen(true);
                          }}
                        >
                          新增计划行
                        </Button>
                      </Permission>
                    </Space>
                    <Table
                      rowKey="id"
                      size="small"
                      pagination={false}
                      dataSource={detail.lines || []}
                      columns={[
                        { title: '类型', dataIndex: 'line_type_display', width: 90 },
                        { title: '名称', dataIndex: 'name' },
                        { title: '阶段', dataIndex: 'phase_name', width: 120, render: (v: string) => v || '-' },
                        { title: '任务', dataIndex: 'task_name', width: 120, render: (v: string) => v || '-' },
                        { title: '数量', dataIndex: 'quantity', width: 100 },
                        { title: '计划金额', dataIndex: 'planned_amount', width: 130, render: (v: any) => money(v) },
                        { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
                        {
                          title: '操作', key: 'action', width: 90,
                          render: (_: any, r: any) => (
                            <Popconfirm title="删除该计划行？" onConfirm={() => removeLine(r)}>
                              <Button type="link" size="small" danger>删除</Button>
                            </Popconfirm>
                          ),
                        },
                      ]}
                    />
                  </>
                ),
              },
            ]}
          />
        )}
      </Drawer>

      <Modal
        title="新增阶段"
        open={phaseModalOpen}
        onCancel={() => setPhaseModalOpen(false)}
        onOk={submitPhase}
        destroyOnClose
      >
        <Form form={phaseForm} layout="vertical">
          <Form.Item name="name" label="阶段名称" rules={[{ required: true, message: '请填写阶段名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="sequence" label="顺序">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="planned_start" label="计划开始">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="planned_end" label="计划结束">
              <DatePicker style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新增任务"
        open={taskModalOpen}
        onCancel={() => setTaskModalOpen(false)}
        onOk={submitTask}
        destroyOnClose
      >
        <Form form={taskForm} layout="vertical">
          <Form.Item name="phase_id" label="所属阶段" rules={[{ required: true, message: '请选择阶段' }]}>
            <Select options={phaseOptions} />
          </Form.Item>
          <Form.Item name="name" label="任务名称" rules={[{ required: true, message: '请填写任务名称' }]}>
            <Input />
          </Form.Item>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="assignee_id" label="负责人">
              <Select
                allowClear
                showSearch
                optionFilterProp="label"
                options={users.map((u: any) => ({ label: u.full_name || u.username, value: u.id }))}
              />
            </Form.Item>
            <Form.Item name="planned_hours" label="计划工时">
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
          </div>
          <Form.Item name="note" label="备注">
            <Input />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新增计划行"
        open={lineModalOpen}
        onCancel={() => setLineModalOpen(false)}
        onOk={submitLine}
        destroyOnClose
      >
        <Form form={lineForm} layout="vertical">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0 12px' }}>
            <Form.Item name="name" label="名称" rules={[{ required: true, message: '请填写名称' }]}>
              <Input />
            </Form.Item>
            <Form.Item name="line_type" label="类型">
              <Select options={LINE_TYPE_OPTIONS} />
            </Form.Item>
            <Form.Item name="phase_id" label="阶段">
              <Select allowClear options={phaseOptions} />
            </Form.Item>
            <Form.Item name="quantity" label="数量">
              <InputNumber min={0} precision={4} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="planned_amount" label="计划金额">
              <InputNumber min={0} precision={2} style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item name="note" label="备注">
              <Input />
            </Form.Item>
          </div>
        </Form>
      </Modal>
    </div>
  );
};

export default ProjectManagement;
