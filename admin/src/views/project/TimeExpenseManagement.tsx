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
import { money, useUsers } from '../../components/m3/common';
import { DocStatusTag } from '../../views/warehouse/common';
import {
  projectApi, projectExpenseTypeApi, projectTimeExpenseApi,
} from '../../services/api';

const DOC_STATUS_OPTIONS = [
  { label: '草稿', value: 'DR' },
  { label: '已完成', value: 'CO' },
  { label: '已作废', value: 'VO' },
  { label: '已冲销', value: 'RE' },
];

const TimeExpenseManagement: React.FC = () => {
  const users = useUsers();

  const [rows, setRows] = useState<any[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [filters, setFilters] = useState<Record<string, any>>({});
  const [keyword, setKeyword] = useState('');
  const [projects, setProjects] = useState<any[]>([]);
  const [expenseTypes, setExpenseTypes] = useState<any[]>([]);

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
      const res = await projectTimeExpenseApi.list(params);
      setRows(res.data?.results || []);
      setCount(res.data?.count || 0);
      setPage(p);
    } catch (e: any) {
      message.error(e?.message || '加载工时费用失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(1);
    projectApi.list({ page_size: 200, status: 'active' })
      .then((res: any) => setProjects(res.data?.results || []))
      .catch(() => {});
    projectExpenseTypeApi.list({ is_active: 'true', page_size: 200 })
      .then((res: any) => setExpenseTypes(res.data?.results || []))
      .catch(() => {});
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
      lines: [{ hours: 1 }],
    });
    setPhases([]);
    setModalOpen(true);
  };

  const openEdit = async (record: any) => {
    try {
      const res = await projectTimeExpenseApi.detail(record.id);
      const data = res.data;
      setEditing(data);
      form.resetFields();
      form.setFieldsValue({
        employee_id: data.employee,
        project_id: data.project,
        doc_date: data.doc_date ? dayjs(data.doc_date) : undefined,
        phase_id: data.phase || undefined,
        description: data.description,
        lines: (data.lines || []).map((l: any) => ({
          expense_type_id: l.expense_type,
          work_date: l.work_date ? dayjs(l.work_date) : undefined,
          hours: Number(l.hours),
          rate: Number(l.rate),
          amount: Number(l.amount),
          note: l.note,
        })),
      });
      loadPhases(data.project);
      setModalOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载工时费用单失败');
    }
  };

  const submitForm = async () => {
    const values = await form.validateFields();
    const payload = {
      employee_id: values.employee_id,
      project_id: values.project_id,
      doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : null,
      phase_id: values.phase_id || null,
      description: values.description || '',
      lines: (values.lines || []).map((it: any) => ({
        expense_type_id: it.expense_type_id,
        work_date: it.work_date ? dayjs(it.work_date).format('YYYY-MM-DD') : null,
        hours: it.hours || 0,
        rate: it.rate ?? null,
        amount: it.amount ?? null,
        note: it.note || '',
      })),
    };
    try {
      if (editing) {
        await projectTimeExpenseApi.update(editing.id, payload);
        message.success('工时费用单已更新');
      } else {
        await projectTimeExpenseApi.create(payload);
        message.success('工时费用单已创建');
      }
      setModalOpen(false);
      load(editing ? page : 1);
    } catch (e: any) {
      message.error(e?.message || '保存失败');
    }
  };

  const doComplete = async (record: any) => {
    try {
      await projectTimeExpenseApi.complete(record.id);
      message.success('工时费用已完成，已生成员工应付');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '完成失败');
    }
  };

  const doVoid = async (record: any) => {
    try {
      await projectTimeExpenseApi.void(record.id);
      message.success(record.doc_status === 'CO' ? '已冲销，应付已回退' : '已作废');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '操作失败');
    }
  };

  const doRemove = async (record: any) => {
    try {
      await projectTimeExpenseApi.remove(record.id);
      message.success('工时费用单已删除');
      load(page);
    } catch (e: any) {
      message.error(e?.message || '删除失败');
    }
  };

  const openDetail = async (record: any) => {
    try {
      const res = await projectTimeExpenseApi.detail(record.id);
      setDetail(res.data);
      setDetailOpen(true);
    } catch (e: any) {
      message.error(e?.message || '加载详情失败');
    }
  };

  const fillRate = (index: number, expenseTypeId: number) => {
    const type = expenseTypes.find((t: any) => t.id === expenseTypeId);
    if (!type) return;
    form.setFieldValue(['lines', index, 'rate'], Number(type.default_rate || 0));
  };

  return (
    <div>
      <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
        <div>
          <h2 style={{ margin: 0 }}>工时费用</h2>
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            完成时生成员工应付（AP）并将金额计入项目合同履约成本
          </div>
        </div>
        <Space>
          <Button icon={<ReloadOutlined />} onClick={() => load(page)}>刷新</Button>
          <Permission required="project:timeexpense:create">
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增工时费用</Button>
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
          style={{ width: 160 }}
          placeholder="员工"
          showSearch
          optionFilterProp="label"
          value={filters.employee_id}
          options={users.map((u: any) => ({ label: u.full_name || u.username, value: u.id }))}
          onChange={(v) => { const next = { ...filters, employee_id: v }; setFilters(next); load(1, next); }}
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
          { title: '单号', dataIndex: 'doc_no', width: 160 },
          {
            title: '项目', key: 'project', width: 220,
            render: (_: any, r: any) => `${r.project_code || ''} ${r.project_name || ''}`.trim() || '-',
          },
          { title: '员工', dataIndex: 'employee_name', width: 110 },
          { title: '日期', dataIndex: 'doc_date', width: 110 },
          { title: '工时', dataIndex: 'total_hours', width: 90, render: (v: any) => Number(v || 0) },
          { title: '金额', dataIndex: 'total_amount', width: 130, render: (v: any) => money(v) },
          { title: '应付单号', dataIndex: 'payable_code', width: 140, render: (v: string) => v || '-' },
          {
            title: '单据状态', dataIndex: 'doc_status', width: 100,
            render: (v: string, r: any) => <DocStatusTag status={v} display={r.doc_status_display} />,
          },
          { title: '过账', dataIndex: 'posted_display', width: 90, render: (v: string) => v || '-' },
          {
            title: '操作', key: 'action', width: 300,
            render: (_: any, record: any) => (
              <Space size={0} wrap>
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => openDetail(record)}>详情</Button>
                {record.doc_status === 'DR' && (
                  <Permission required="project:timeexpense:update">
                    <Button type="link" size="small" icon={<EditOutlined />} onClick={() => openEdit(record)}>编辑</Button>
                  </Permission>
                )}
                {record.doc_status === 'DR' && (
                  <Permission required="project:timeexpense:status">
                    <Popconfirm title="完成工时费用？将生成员工应付" onConfirm={() => doComplete(record)}>
                      <Button type="link" size="small" icon={<CheckCircleOutlined />}>完成</Button>
                    </Popconfirm>
                  </Permission>
                )}
                {['DR', 'CO'].includes(record.doc_status) && (
                  <Permission required="project:timeexpense:status">
                    <Popconfirm
                      title={record.doc_status === 'CO' ? '冲销该工时费用？未付款的应付将被删除' : '作废该工时费用单？'}
                      onConfirm={() => doVoid(record)}
                    >
                      <Button type="link" size="small" icon={<RollbackOutlined />}>
                        {record.doc_status === 'CO' ? '冲销' : '作废'}
                      </Button>
                    </Popconfirm>
                  </Permission>
                )}
                {record.doc_status === 'DR' && (
                  <Permission required="project:timeexpense:delete">
                    <Popconfirm title="删除该工时费用单？" onConfirm={() => doRemove(record)}>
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
        title={editing ? '编辑工时费用单' : '新增工时费用单'}
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={submitForm}
        width={1040}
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
                  loadPhases(v);
                }}
              />
            </Form.Item>
            <Form.Item
              name="employee_id"
              label="员工"
              rules={[{ required: true, message: '请选择员工' }]}
            >
              <Select
                showSearch
                optionFilterProp="label"
                options={users.map((u: any) => ({ label: u.full_name || u.username, value: u.id }))}
              />
            </Form.Item>
            <Form.Item name="doc_date" label="单据日期">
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
                <div style={{ marginBottom: 8, fontWeight: 500 }}>工时明细</div>
                <Table
                  dataSource={fields}
                  rowKey="key"
                  pagination={false}
                  size="small"
                  columns={[
                    {
                      title: '费用类型', key: 'expense_type', width: 180,
                      render: (_: any, field: any) => (
                        <Form.Item
                          name={[field.name, 'expense_type_id']}
                          rules={[{ required: true, message: '请选择费用类型' }]}
                          style={{ marginBottom: 0 }}
                        >
                          <Select
                            options={expenseTypes.map((t: any) => ({
                              label: `${t.name}（${t.default_rate}）`, value: t.id,
                            }))}
                            onChange={(v) => fillRate(field.name, v)}
                          />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '工作日期', key: 'work_date', width: 150,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'work_date']} style={{ marginBottom: 0 }}>
                          <DatePicker style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '工时', key: 'hours', width: 100,
                      render: (_: any, field: any) => (
                        <Form.Item
                          name={[field.name, 'hours']}
                          rules={[{ required: true, message: '请填写工时' }]}
                          style={{ marginBottom: 0 }}
                        >
                          <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '费率', key: 'rate', width: 120,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'rate']} style={{ marginBottom: 0 }}>
                          <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '金额（留空按工时×费率）', key: 'amount', width: 150,
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'amount']} style={{ marginBottom: 0 }}>
                          <InputNumber min={0} precision={2} style={{ width: '100%' }} />
                        </Form.Item>
                      ),
                    },
                    {
                      title: '备注', key: 'note',
                      render: (_: any, field: any) => (
                        <Form.Item name={[field.name, 'note']} style={{ marginBottom: 0 }}>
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
                  onClick={() => add({ hours: 1 })}
                >
                  + 添加工时明细
                </Button>
              </div>
            )}
          </Form.List>
        </Form>
      </Modal>

      <Drawer
        title={`工时费用 ${detail?.doc_no || ''}`}
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        width={860}
      >
        {detail && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 16 }}>
              <div>项目：{detail.project_code} {detail.project_name}</div>
              <div>员工：{detail.employee_name || '-'}</div>
              <div>日期：{detail.doc_date || '-'}</div>
              <div>单据状态：<DocStatusTag status={detail.doc_status} display={detail.doc_status_display} /></div>
              <div>总工时：{Number(detail.total_hours || 0)}</div>
              <div>总金额：{money(detail.total_amount)}</div>
              <div>应付单号：{detail.payable_code || '-'}</div>
              <div>过账：{detail.posted_display || '-'}</div>
              <div>阶段：{detail.phase_name || '-'}</div>
              <div>制单人：{detail.created_by_name || '-'}</div>
              <div style={{ gridColumn: '1 / -1' }}>备注：{detail.description || '-'}</div>
              {detail.posting_note && <div style={{ gridColumn: '1 / -1' }}>过账备注：{detail.posting_note}</div>}
            </div>
            <Table
              rowKey="id"
              dataSource={detail.lines || []}
              pagination={false}
              size="small"
              columns={[
                { title: '费用类型', dataIndex: 'expense_type_name', width: 140 },
                { title: '任务', dataIndex: 'task_name', width: 120, render: (v: string) => v || '-' },
                { title: '工作日期', dataIndex: 'work_date', width: 110 },
                { title: '工时', dataIndex: 'hours', width: 90, render: (v: any) => Number(v || 0) },
                { title: '费率', dataIndex: 'rate', width: 110, render: (v: any) => money(v) },
                { title: '金额', dataIndex: 'amount', width: 130, render: (v: any) => money(v) },
                { title: '备注', dataIndex: 'note', render: (v: string) => v || '-' },
              ]}
            />
          </>
        )}
      </Drawer>
    </div>
  );
};

export default TimeExpenseManagement;
