import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Descriptions, Form, Input, InputNumber, Modal, Popconfirm,
  Select, Space, Table, Tabs, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { hrApi } from '../../services/api';

const DOC_STATUS: Record<string, { text: string; color: string }> = {
  DR: { text: '草稿', color: 'default' },
  IP: { text: '处理中', color: 'processing' },
  CO: { text: '已完成', color: 'success' },
  VO: { text: '已作废', color: 'default' },
  RE: { text: '已冲销', color: 'warning' },
};

const tabFromPath = (path: string) => {
  if (path.includes('/hr/jobs')) return 'jobs';
  if (path.includes('/hr/assignments')) return 'assignments';
  if (path.includes('/hr/types')) return 'types';
  if (path.includes('/hr/payrolls')) return 'payrolls';
  return 'categories';
};

const money = (v: any) => `¥${Number(v || 0).toFixed(2)}`;

const HrCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<any[]>([]);
  const [catCount, setCatCount] = useState(0);
  const [catPage, setCatPage] = useState(1);
  const [jobs, setJobs] = useState<any[]>([]);
  const [jobCount, setJobCount] = useState(0);
  const [jobPage, setJobPage] = useState(1);
  const [assignments, setAssignments] = useState<any[]>([]);
  const [assignCount, setAssignCount] = useState(0);
  const [assignPage, setAssignPage] = useState(1);
  const [types, setTypes] = useState<any[]>([]);
  const [typeCount, setTypeCount] = useState(0);
  const [typePage, setTypePage] = useState(1);
  const [payrolls, setPayrolls] = useState<any[]>([]);
  const [payrollCount, setPayrollCount] = useState(0);
  const [payrollPage, setPayrollPage] = useState(1);
  const [employees, setEmployees] = useState<any[]>([]);

  const [catModal, setCatModal] = useState(false);
  const [catEdit, setCatEdit] = useState<any>(null);
  const [catForm] = Form.useForm();
  const [jobModal, setJobModal] = useState(false);
  const [jobEdit, setJobEdit] = useState<any>(null);
  const [jobForm] = Form.useForm();
  const [assignModal, setAssignModal] = useState(false);
  const [assignEdit, setAssignEdit] = useState<any>(null);
  const [assignForm] = Form.useForm();
  const [typeModal, setTypeModal] = useState(false);
  const [typeEdit, setTypeEdit] = useState<any>(null);
  const [typeForm] = Form.useForm();
  const [genModal, setGenModal] = useState(false);
  const [genForm] = Form.useForm();
  const [payrollDetail, setPayrollDetail] = useState<any>(null);

  const employeeOptions = useMemo(
    () => employees.map((e) => ({ label: `${e.name}（${e.username}）`, value: e.id })),
    [employees],
  );
  const jobOptions = useMemo(
    () => jobs.map((j) => ({ label: `${j.code} ${j.name}`, value: j.id })),
    [jobs],
  );
  const catOptions = useMemo(
    () => categories.map((c) => ({ label: `${c.code} ${c.name}`, value: c.id })),
    [categories],
  );

  const loadCategories = async (p = 1) => {
    setLoading(true);
    try {
      const res = await hrApi.categories({ page: p, page_size: 20 });
      setCategories(res.data?.results || []);
      setCatCount(res.data?.count || 0);
      setCatPage(p);
    } catch (e: any) { message.error(e?.message || '加载职类失败'); }
    finally { setLoading(false); }
  };
  const loadJobs = async (p = 1) => {
    setLoading(true);
    try {
      const res = await hrApi.jobs({ page: p, page_size: 20 });
      setJobs(res.data?.results || []);
      setJobCount(res.data?.count || 0);
      setJobPage(p);
    } catch (e: any) { message.error(e?.message || '加载职位失败'); }
    finally { setLoading(false); }
  };
  const loadAssignments = async (p = 1) => {
    setLoading(true);
    try {
      const res = await hrApi.assignments({ page: p, page_size: 20 });
      setAssignments(res.data?.results || []);
      setAssignCount(res.data?.count || 0);
      setAssignPage(p);
    } catch (e: any) { message.error(e?.message || '加载任职失败'); }
    finally { setLoading(false); }
  };
  const loadTypes = async (p = 1) => {
    setLoading(true);
    try {
      const res = await hrApi.types({ page: p, page_size: 50 });
      setTypes(res.data?.results || []);
      setTypeCount(res.data?.count || 0);
      setTypePage(p);
    } catch (e: any) { message.error(e?.message || '加载薪资项失败'); }
    finally { setLoading(false); }
  };
  const loadPayrolls = async (p = 1) => {
    setLoading(true);
    try {
      const res = await hrApi.payrolls({ page: p, page_size: 20 });
      setPayrolls(res.data?.results || []);
      setPayrollCount(res.data?.count || 0);
      setPayrollPage(p);
    } catch (e: any) { message.error(e?.message || '加载薪资单失败'); }
    finally { setLoading(false); }
  };
  const loadEmployees = async () => {
    try {
      const res = await hrApi.employees({ page: 1, page_size: 200 });
      setEmployees(res.data?.results || []);
    } catch { /* ignore */ }
  };

  useEffect(() => {
    loadCategories();
    loadJobs();
    loadTypes();
    loadEmployees();
    loadPayrolls();
  }, []);

  const refreshAll = () => {
    if (tab === 'categories') loadCategories(catPage);
    if (tab === 'jobs') loadJobs(jobPage);
    if (tab === 'assignments') loadAssignments(assignPage);
    if (tab === 'types') loadTypes(typePage);
    if (tab === 'payrolls') loadPayrolls(payrollPage);
  };

  /* ------------------------------ 职类 ------------------------------ */
  const submitCategory = async () => {
    const values = await catForm.validateFields();
    try {
      if (catEdit) await hrApi.updateCategory(catEdit.id, values);
      else await hrApi.createCategory(values);
      message.success('已保存');
      setCatModal(false); setCatEdit(null); catForm.resetFields();
      loadCategories(catEdit ? catPage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  /* ------------------------------ 职位 ------------------------------ */
  const submitJob = async () => {
    const values = await jobForm.validateFields();
    try {
      if (jobEdit) await hrApi.updateJob(jobEdit.id, values);
      else await hrApi.createJob(values);
      message.success('已保存');
      setJobModal(false); setJobEdit(null); jobForm.resetFields();
      loadJobs(jobEdit ? jobPage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  /* ------------------------------ 任职 ------------------------------ */
  const submitAssignment = async () => {
    const values = await assignForm.validateFields();
    const payload: any = {
      ...values,
      start_date: values.start_date ? dayjs(values.start_date).format('YYYY-MM-DD') : undefined,
      end_date: values.end_date ? dayjs(values.end_date).format('YYYY-MM-DD') : null,
    };
    try {
      if (assignEdit) await hrApi.updateAssignment(assignEdit.id, payload);
      else await hrApi.createAssignment(payload);
      message.success('已保存');
      setAssignModal(false); setAssignEdit(null); assignForm.resetFields();
      loadAssignments(assignEdit ? assignPage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const endAssignment = async (row: any) => {
    try {
      await hrApi.endAssignment(row.id);
      message.success('已结束任职');
      loadAssignments(assignPage);
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };

  /* ------------------------------ 薪资项 ------------------------------ */
  const submitType = async () => {
    const values = await typeForm.validateFields();
    try {
      if (typeEdit) await hrApi.updateType(typeEdit.id, values);
      else await hrApi.createType(values);
      message.success('已保存');
      setTypeModal(false); setTypeEdit(null); typeForm.resetFields();
      loadTypes(typeEdit ? typePage : 1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  /* ------------------------------ 薪资单 ------------------------------ */
  const submitGenerate = async () => {
    const values = await genForm.validateFields();
    try {
      await hrApi.generatePayroll({
        period: values.period,
        doc_date: values.doc_date ? dayjs(values.doc_date).format('YYYY-MM-DD') : undefined,
        apply_attendance: !!values.apply_attendance,
        apply_iit: !!values.apply_iit,
        note: values.note || '',
      });
      message.success('薪资单已生成');
      setGenModal(false); genForm.resetFields();
      loadPayrolls(1);
    } catch (e: any) { message.error(e?.message || '生成失败'); }
  };

  const completePayroll = async (row: any) => {
    try {
      await hrApi.completePayroll(row.id);
      message.success('已完成并生成应付');
      loadPayrolls(payrollPage);
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };
  const voidPayroll = async (row: any) => {
    try {
      await hrApi.voidPayroll(row.id);
      message.success('已冲销/作废');
      loadPayrolls(payrollPage);
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };
  const openPayroll = async (row: any) => {
    try {
      const res = await hrApi.payrollDetail(row.id);
      setPayrollDetail(res.data);
    } catch (e: any) { message.error(e?.message || '加载明细失败'); }
  };

  const categoryColumns = [
    { title: '编码', dataIndex: 'code', width: 120 },
    { title: '名称', dataIndex: 'name' },
    { title: '职位数', dataIndex: 'job_count', width: 90 },
    { title: '状态', dataIndex: 'is_active', width: 90,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>) },
    {
      title: '操作', width: 160,
      render: (_: any, row: any) => (
        <Space>
          <Permission required="hr:category:manage">
            <Button size="small" onClick={() => {
              setCatEdit(row);
              catForm.setFieldsValue({ ...row });
              setCatModal(true);
            }}>编辑</Button>
            <Popconfirm title="删除该职类？" onConfirm={async () => {
              try { await hrApi.deleteCategory(row.id); message.success('已删除'); loadCategories(catPage); }
              catch (e: any) { message.error(e?.message || '删除失败'); }
            }}>
              <Button size="small" danger>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const jobColumns = [
    { title: '编码', dataIndex: 'code', width: 120 },
    { title: '名称', dataIndex: 'name' },
    { title: '职类', dataIndex: 'category_name', width: 160 },
    { title: '任职数', dataIndex: 'assignment_count', width: 90 },
    { title: '状态', dataIndex: 'is_active', width: 90,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>) },
    {
      title: '操作', width: 160,
      render: (_: any, row: any) => (
        <Space>
          <Permission required="hr:job:manage">
            <Button size="small" onClick={() => {
              setJobEdit(row);
              jobForm.setFieldsValue({ ...row });
              setJobModal(true);
            }}>编辑</Button>
            <Popconfirm title="删除该职位？" onConfirm={async () => {
              try { await hrApi.deleteJob(row.id); message.success('已删除'); loadJobs(jobPage); }
              catch (e: any) { message.error(e?.message || '删除失败'); }
            }}>
              <Button size="small" danger>删除</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const assignmentColumns = [
    { title: '员工', dataIndex: 'employee_name', width: 130 },
    { title: '职位', width: 200,
      render: (_: any, row: any) => `${row.job_code} ${row.job_name}` },
    { title: '开始', dataIndex: 'start_date', width: 120 },
    { title: '结束', dataIndex: 'end_date', width: 120,
      render: (v: string) => v || <Tag color="green">在职</Tag> },
    { title: '主职', dataIndex: 'is_primary', width: 80,
      render: (v: boolean) => (v ? '是' : '否') },
    { title: '月基本工资', dataIndex: 'salary', width: 130,
      render: (v: any) => money(v) },
    {
      title: '操作', width: 190,
      render: (_: any, row: any) => (
        <Space>
          <Permission required="hr:assignment:manage">
            <Button size="small" onClick={() => {
              setAssignEdit(row);
              assignForm.setFieldsValue({
                ...row,
                start_date: row.start_date ? dayjs(row.start_date) : undefined,
                end_date: row.end_date ? dayjs(row.end_date) : undefined,
              });
              setAssignModal(true);
            }}>编辑</Button>
            {!row.end_date && (
              <Popconfirm title="结束该任职？" onConfirm={() => endAssignment(row)}>
                <Button size="small" danger>结束</Button>
              </Popconfirm>
            )}
          </Permission>
        </Space>
      ),
    },
  ];

  const typeColumns = [
    { title: '编码', dataIndex: 'code', width: 120 },
    { title: '名称', dataIndex: 'name' },
    { title: '类型', dataIndex: 'type', width: 100,
      render: (v: string) => (v === 'earning'
        ? <Tag color="blue">收入项</Tag> : <Tag color="orange">扣减项</Tag>) },
    { title: '默认金额', dataIndex: 'default_amount', width: 120,
      render: (v: any) => money(v) },
    { title: '计税', dataIndex: 'taxable', width: 80, render: (v: boolean) => (v ? '是' : '否') },
    { title: '排序', dataIndex: 'sort_order', width: 80 },
    {
      title: '操作', width: 160,
      render: (_: any, row: any) => (
        <Space>
          <Permission required="hr:type:manage">
            <Button size="small" onClick={() => {
              setTypeEdit(row);
              typeForm.setFieldsValue({ ...row });
              setTypeModal(true);
            }}>编辑</Button>
            <Popconfirm title="停用该薪资项？" onConfirm={async () => {
              try { await hrApi.deleteType(row.id); message.success('已停用'); loadTypes(typePage); }
              catch (e: any) { message.error(e?.message || '操作失败'); }
            }}>
              <Button size="small" danger>停用</Button>
            </Popconfirm>
          </Permission>
        </Space>
      ),
    },
  ];

  const payrollColumns = [
    { title: '单号', dataIndex: 'code', width: 160 },
    { title: '期间', dataIndex: 'period', width: 100 },
    { title: '业务日期', dataIndex: 'doc_date', width: 120 },
    { title: '员工数', dataIndex: 'line_count', width: 80 },
    { title: '应发', dataIndex: 'total_gross', width: 120,
      render: (v: any) => money(v) },
    { title: '扣减', dataIndex: 'total_deduction', width: 110,
      render: (v: any) => money(v) },
    { title: '实发', dataIndex: 'total_net', width: 120,
      render: (v: any) => money(v) },
    { title: '状态', dataIndex: 'doc_status', width: 100,
      render: (v: string) => {
        const cfg = DOC_STATUS[v] || { text: v, color: 'default' };
        return <Tag color={cfg.color}>{cfg.text}</Tag>;
      } },
    { title: '过账', dataIndex: 'posted', width: 90,
      render: (v: string) => (v === 'Y' ? <Tag color="green">已过账</Tag> : <Tag>{v || 'N'}</Tag>) },
    {
      title: '操作', width: 260,
      render: (_: any, row: any) => (
        <Space>
          <Button size="small" onClick={() => openPayroll(row)}>明细</Button>
          <Permission required="hr:payroll:complete">
            {row.doc_status === 'DR' && (
              <Popconfirm title="完成薪资单并生成应付？" onConfirm={() => completePayroll(row)}>
                <Button size="small" type="primary">完成</Button>
              </Popconfirm>
            )}
            {(row.doc_status === 'CO' || row.doc_status === 'IP') && (
              <Popconfirm title="作废/冲销该薪资单？" onConfirm={() => voidPayroll(row)}>
                <Button size="small" danger>冲销</Button>
              </Popconfirm>
            )}
            {row.doc_status === 'DR' && (
              <Popconfirm title="删除草稿薪资单？" onConfirm={async () => {
                try { await hrApi.deletePayroll(row.id); message.success('已删除'); loadPayrolls(payrollPage); }
                catch (e: any) { message.error(e?.message || '删除失败'); }
              }}>
                <Button size="small">删除</Button>
              </Popconfirm>
            )}
          </Permission>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        tabBarExtraContent={(
          <Button icon={<ReloadOutlined />} onClick={refreshAll}>刷新</Button>
        )}
        items={[
          {
            key: 'categories', label: '职类',
            children: (
              <>
                <Permission required="hr:category:manage">
                  <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                    onClick={() => { setCatEdit(null); catForm.resetFields(); setCatModal(true); }}>
                    新增职类
                  </Button>
                </Permission>
                <Table rowKey="id" size="small" loading={loading}
                  columns={categoryColumns} dataSource={categories}
                  pagination={{ current: catPage, total: catCount, pageSize: 20, onChange: loadCategories }} />
              </>
            ),
          },
          {
            key: 'jobs', label: '职位',
            children: (
              <>
                <Permission required="hr:job:manage">
                  <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                    onClick={() => { setJobEdit(null); jobForm.resetFields(); setJobModal(true); }}>
                    新增职位
                  </Button>
                </Permission>
                <Table rowKey="id" size="small" loading={loading}
                  columns={jobColumns} dataSource={jobs}
                  pagination={{ current: jobPage, total: jobCount, pageSize: 20, onChange: loadJobs }} />
              </>
            ),
          },
          {
            key: 'assignments', label: '任职',
            children: (
              <>
                <Permission required="hr:assignment:manage">
                  <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                    onClick={() => {
                      setAssignEdit(null); assignForm.resetFields();
                      assignForm.setFieldsValue({ is_primary: true, start_date: dayjs() });
                      setAssignModal(true);
                    }}>
                    新增任职
                  </Button>
                </Permission>
                <Table rowKey="id" size="small" loading={loading}
                  columns={assignmentColumns} dataSource={assignments}
                  pagination={{ current: assignPage, total: assignCount, pageSize: 20, onChange: loadAssignments }} />
              </>
            ),
          },
          {
            key: 'types', label: '薪资项',
            children: (
              <>
                <Permission required="hr:type:manage">
                  <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                    onClick={() => { setTypeEdit(null); typeForm.resetFields(); setTypeModal(true); }}>
                    新增薪资项
                  </Button>
                </Permission>
                <Table rowKey="id" size="small" loading={loading}
                  columns={typeColumns} dataSource={types}
                  pagination={{ current: typePage, total: typeCount, pageSize: 50, onChange: loadTypes }} />
              </>
            ),
          },
          {
            key: 'payrolls', label: '薪资单',
            children: (
              <>
                <Permission required="hr:payroll:create">
                  <Button type="primary" icon={<PlusOutlined />} style={{ marginBottom: 12 }}
                    onClick={() => {
                      genForm.resetFields();
                      genForm.setFieldsValue({
                        period: dayjs().format('YYYYMM'),
                        apply_attendance: false,
                        apply_iit: false,
                      });
                      setGenModal(true);
                    }}>
                    生成薪资单
                  </Button>
                </Permission>
                <Table rowKey="id" size="small" loading={loading}
                  columns={payrollColumns} dataSource={payrolls}
                  pagination={{ current: payrollPage, total: payrollCount, pageSize: 20, onChange: loadPayrolls }} />
              </>
            ),
          },
        ]}
      />

      <Modal title={catEdit ? '编辑职类' : '新增职类'} open={catModal}
        onCancel={() => { setCatModal(false); setCatEdit(null); }} onOk={submitCategory} destroyOnClose>
        <Form form={catForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!catEdit} placeholder="如 TECH" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
          {catEdit && (
            <Form.Item name="is_active" label="启用">
              <Select options={[{ label: '启用', value: true }, { label: '停用', value: false }]} />
            </Form.Item>
          )}
        </Form>
      </Modal>

      <Modal title={jobEdit ? '编辑职位' : '新增职位'} open={jobModal}
        onCancel={() => { setJobModal(false); setJobEdit(null); }} onOk={submitJob} destroyOnClose>
        <Form form={jobForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!jobEdit} placeholder="如 DEV" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="category_id" label="职类">
            <Select allowClear options={catOptions} />
          </Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={assignEdit ? '编辑任职' : '新增任职'} open={assignModal}
        onCancel={() => { setAssignModal(false); setAssignEdit(null); }} onOk={submitAssignment} destroyOnClose>
        <Form form={assignForm} layout="vertical">
          <Form.Item name="employee_id" label="员工" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={employeeOptions} disabled={!!assignEdit} />
          </Form.Item>
          <Form.Item name="job_id" label="职位" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={jobOptions} />
          </Form.Item>
          <Form.Item name="start_date" label="任职开始" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="end_date" label="任职结束">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="is_primary" label="主职">
            <Select options={[{ label: '是', value: true }, { label: '否', value: false }]} />
          </Form.Item>
          <Form.Item name="salary" label="月度基本工资" rules={[{ required: true }]}>
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title={typeEdit ? '编辑薪资项' : '新增薪资项'} open={typeModal}
        onCancel={() => { setTypeModal(false); setTypeEdit(null); }} onOk={submitType} destroyOnClose>
        <Form form={typeForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!typeEdit} placeholder="如 BONUS" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '收入项', value: 'earning' }, { label: '扣减项', value: 'deduction' },
            ]} />
          </Form.Item>
          <Form.Item name="default_amount" label="默认金额">
            <InputNumber min={0} precision={2} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="taxable" label="计税">
            <Select options={[{ label: '是', value: true }, { label: '否', value: false }]} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title="生成薪资单" open={genModal}
        onCancel={() => setGenModal(false)} onOk={submitGenerate} destroyOnClose>
        <Form form={genForm} layout="vertical">
          <Form.Item name="period" label="薪资期间（YYYYMM）" rules={[{ required: true }]}>
            <Input placeholder="如 202611" />
          </Form.Item>
          <Form.Item name="doc_date" label="业务日期">
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="apply_attendance" label="计入考勤（加班费/缺勤扣款）">
            <Select options={[{ label: '否', value: false }, { label: '是', value: true }]} />
          </Form.Item>
          <Form.Item name="apply_iit" label="计算个人所得税（累计预扣）">
            <Select options={[{ label: '否', value: false }, { label: '是', value: true }]} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
          <div style={{ color: '#888' }}>
            按期间内主职任职与启用薪资项的默认金额生成；完成后逐员工生成应付账款并过账。
            勾选考勤后按月度汇总计加班费与缺勤扣款，勾选个税后按累计预扣法扣除专项附加扣除。
          </div>
        </Form>
      </Modal>

      <Modal title={payrollDetail ? `薪资明细 ${payrollDetail.code}` : '薪资明细'}
        open={!!payrollDetail} width={900} footer={null}
        onCancel={() => setPayrollDetail(null)}>
        {payrollDetail && (
          <>
            <Descriptions size="small" column={4} style={{ marginBottom: 12 }}>
              <Descriptions.Item label="期间">{payrollDetail.period}</Descriptions.Item>
              <Descriptions.Item label="应发">{money(payrollDetail.total_gross)}</Descriptions.Item>
              <Descriptions.Item label="扣减">{money(payrollDetail.total_deduction)}</Descriptions.Item>
              <Descriptions.Item label="实发">{money(payrollDetail.total_net)}</Descriptions.Item>
            </Descriptions>
            <Table rowKey="id" size="small" pagination={false} scroll={{ x: 1050 }}
              dataSource={payrollDetail.lines || []}
              expandable={{
                expandedRowRender: (row: any) => (
                  <Table rowKey="id" size="small" pagination={false}
                    dataSource={row.items || []}
                    columns={[
                      { title: '薪资项', dataIndex: 'payroll_type_name', width: 160 },
                      { title: '类型', dataIndex: 'item_type', width: 100,
                        render: (v: string) => (v === 'earning' ? '收入' : '扣减') },
                      { title: '金额', dataIndex: 'amount', width: 120,
                        render: (v: any) => money(v) },
                      { title: '备注', dataIndex: 'note' },
                    ]} />
                ),
              }}
              columns={[
                { title: '员工', dataIndex: 'employee_name', width: 120 },
                { title: '职位', width: 160,
                  render: (_: any, row: any) => `${row.job_code || ''} ${row.job_name || ''}` },
                { title: '基本工资', dataIndex: 'base_salary', width: 110,
                  render: (v: any) => money(v) },
                { title: '应发', dataIndex: 'gross', width: 110,
                  render: (v: any) => money(v) },
                { title: '计税收入', dataIndex: 'taxable_income', width: 110,
                  render: (v: any) => money(v) },
                { title: '专项扣除', dataIndex: 'special_deduction', width: 100,
                  render: (v: any) => money(v) },
                { title: '个税', dataIndex: 'tax_amount', width: 100,
                  render: (v: any) => money(v) },
                { title: '累计应纳税所得', dataIndex: 'cumulative_taxable', width: 120,
                  render: (v: any) => money(v) },
                { title: '扣减', dataIndex: 'deductions', width: 110,
                  render: (v: any) => money(v) },
                { title: '实发', dataIndex: 'net_pay', width: 120,
                  render: (v: any) => money(v) },
                { title: '应付单', dataIndex: 'payable', width: 100,
                  render: (v: any) => (v ? `#${v}` : '-') },
              ]} />
          </>
        )}
      </Modal>
    </div>
  );
};

export default HrCenter;
