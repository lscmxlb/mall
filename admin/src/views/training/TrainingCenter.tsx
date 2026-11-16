import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Table, Tabs, Tag, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { trainingApi, userApi } from '../../services/api';

const CLASS_STATUS: Record<string, { text: string; color: string }> = {
  planned: { text: '计划中', color: 'default' },
  open: { text: '报名中', color: 'processing' },
  closed: { text: '已结束', color: 'success' },
  cancelled: { text: '已取消', color: 'error' },
};
const ENROLL_STATUS: Record<string, { text: string; color: string }> = {
  enrolled: { text: '已报名', color: 'blue' },
  completed: { text: '已完成', color: 'green' },
  cancelled: { text: '已取消', color: 'default' },
};

const TrainingCenter: React.FC = () => {
  const [tab, setTab] = useState('classes');
  const [loading, setLoading] = useState(false);
  const [courses, setCourses] = useState<any[]>([]);
  const [classes, setClasses] = useState<any[]>([]);
  const [enrollments, setEnrollments] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);

  const [courseModal, setCourseModal] = useState(false);
  const [courseEdit, setCourseEdit] = useState<any>(null);
  const [courseForm] = Form.useForm();
  const [classModal, setClassModal] = useState(false);
  const [classForm] = Form.useForm();
  const [enrollModal, setEnrollModal] = useState(false);
  const [enrollForm] = Form.useForm();
  const [classFilter, setClassFilter] = useState<number | undefined>();

  const courseOptions = useMemo(
    () => courses.map((c) => ({ label: `${c.name}（${c.code}）`, value: c.id })),
    [courses]);
  const userOptions = useMemo(
    () => users.map((u) => ({ label: u.full_name || u.username, value: u.id })), [users]);
  const classOptions = useMemo(
    () => classes.map((c) => ({ label: `${c.name}（${c.code}）`, value: c.id })), [classes]);

  const after = (msg: string) => { message.success(msg); };

  const loadCourses = async () => {
    try {
      const res = await trainingApi.courses();
      setCourses(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载课程失败'); }
  };
  const loadClasses = async () => {
    setLoading(true);
    try {
      const res = await trainingApi.classes();
      setClasses(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载班次失败'); }
    finally { setLoading(false); }
  };
  const loadEnrollments = async () => {
    setLoading(true);
    try {
      const params: Record<string, any> = {};
      if (classFilter) params.class = classFilter;
      const res = await trainingApi.enrollments(params);
      setEnrollments(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载报名失败'); }
    finally { setLoading(false); }
  };
  const loadUsers = async () => {
    try {
      const res = await userApi.list({ page_size: 200 });
      setUsers(res.data?.results || []);
    } catch { /* ignore */ }
  };
  const loadStats = async () => {
    try { setStats((await trainingApi.stats()).data); } catch { /* ignore */ }
  };

  useEffect(() => {
    loadCourses(); loadUsers(); loadStats();
  }, []);
  useEffect(() => {
    if (tab === 'classes') loadClasses();
    if (tab === 'enrollments') loadEnrollments();
  }, [tab, classFilter]);

  const saveCourse = async () => {
    const values = await courseForm.validateFields();
    try {
      if (courseEdit) await trainingApi.updateCourse(courseEdit.id, values);
      else await trainingApi.createCourse(values);
      setCourseModal(false);
      after('课程已保存');
      loadCourses(); loadStats();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const saveClass = async () => {
    const values = await classForm.validateFields();
    const payload = {
      ...values,
      start_date: values.start_date ? values.start_date.format('YYYY-MM-DD') : null,
      end_date: values.end_date ? values.end_date.format('YYYY-MM-DD') : null,
    };
    try {
      await trainingApi.createClass(payload);
      setClassModal(false);
      after('班次已创建');
      loadClasses(); loadStats();
    } catch (e: any) { message.error(e?.message || '创建失败'); }
  };

  const saveEnrollment = async () => {
    const values = await enrollForm.validateFields();
    try {
      await trainingApi.createEnrollment(values);
      setEnrollModal(false);
      after('报名成功');
      loadEnrollments(); loadStats();
    } catch (e: any) { message.error(e?.message || '报名失败'); }
  };

  return (
    <div>
      <Space style={{ marginBottom: 12 }} wrap>
        {stats && (
          <Space>
            <Tag color="blue">课程 {stats.trainings}</Tag>
            <Tag color="processing">报名中 {stats.open_classes}</Tag>
            <Tag>报名 {stats.enrollments}</Tag>
            <Tag color="success">结业 {stats.completed}</Tag>
          </Space>
        )}
      </Space>
      <Tabs
        activeKey={tab}
        onChange={setTab}
        items={[
          {
            key: 'classes', label: '培训班次',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <Permission required="project:training:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      classForm.resetFields();
                      classForm.setFieldsValue({ capacity: 30 });
                      setClassModal(true);
                    }}>新建班次</Button>
                  </Permission>
                  <Button icon={<ReloadOutlined />} onClick={() => { loadClasses(); loadStats(); }}>
                    刷新
                  </Button>
                </Space>
                <Table
                  size="small" rowKey="id" loading={loading} dataSource={classes}
                  columns={[
                    { title: '编号', dataIndex: 'code', width: 140 },
                    { title: '班次', dataIndex: 'name' },
                    { title: '课程', dataIndex: 'training_name', width: 150 },
                    { title: '开始', dataIndex: 'start_date', width: 110,
                      render: (v: string) => (v || '-') },
                    { title: '结束', dataIndex: 'end_date', width: 110,
                      render: (v: string) => (v || '-') },
                    { title: '讲师', dataIndex: 'instructor', width: 100 },
                    { title: '地点', dataIndex: 'location', width: 130 },
                    { title: '报名/容量', width: 100,
                      render: (_: any, row: any) => `${row.enrolled_count}/${row.capacity}` },
                    {
                      title: '状态', dataIndex: 'status', width: 100,
                      render: (v: string) => (
                        <Tag color={CLASS_STATUS[v]?.color}>{CLASS_STATUS[v]?.text}</Tag>
                      ),
                    },
                    {
                      title: '操作', width: 230, render: (_: any, row: any) => (
                        <Space>
                          {(row.status === 'planned') && (
                            <Permission required="project:training:manage">
                              <a onClick={async () => {
                                await trainingApi.classAction(row.id, 'open');
                                after('已开放报名'); loadClasses();
                              }}>开放报名</a>
                            </Permission>
                          )}
                          {(row.status === 'open' || row.status === 'planned') && (
                            <Permission required="project:training:enroll">
                              <a onClick={() => {
                                enrollForm.resetFields();
                                enrollForm.setFieldsValue({ class_id: row.id });
                                setEnrollModal(true);
                              }}>报名</a>
                            </Permission>
                          )}
                          {row.status === 'open' && (
                            <Permission required="project:training:manage">
                              <Popconfirm title="关闭该班次？" onConfirm={async () => {
                                await trainingApi.classAction(row.id, 'close');
                                after('已关闭'); loadClasses();
                              }}>
                                <a>结班</a>
                              </Popconfirm>
                            </Permission>
                          )}
                          {(row.status === 'planned' || row.status === 'open') && (
                            <Permission required="project:training:manage">
                              <Popconfirm title="取消该班次？" onConfirm={async () => {
                                await trainingApi.classAction(row.id, 'cancel');
                                after('已取消'); loadClasses();
                              }}>
                                <a>取消</a>
                              </Popconfirm>
                            </Permission>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: 'courses', label: '培训课程',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Permission required="project:training:manage">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      setCourseEdit(null);
                      courseForm.resetFields();
                      setCourseModal(true);
                    }}>新建课程</Button>
                  </Permission>
                </Space>
                <Table
                  size="small" rowKey="id" dataSource={courses} pagination={false}
                  columns={[
                    { title: '编码', dataIndex: 'code', width: 140 },
                    { title: '课程', dataIndex: 'name' },
                    { title: '类别', dataIndex: 'category', width: 140 },
                    { title: '课时', dataIndex: 'duration_hours', width: 90 },
                    { title: '班次', dataIndex: 'class_count', width: 80 },
                    {
                      title: '操作', width: 140, render: (_: any, row: any) => (
                        <Space>
                          <Permission required="project:training:manage">
                            <a onClick={() => {
                              setCourseEdit(row);
                              courseForm.resetFields();
                              courseForm.setFieldsValue(row);
                              setCourseModal(true);
                            }}>编辑</a>
                          </Permission>
                          <Permission required="project:training:manage">
                            <Popconfirm title="删除该课程？" onConfirm={async () => {
                              try {
                                await trainingApi.deleteCourse(row.id);
                                after('已删除'); loadCourses();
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
            key: 'enrollments', label: '报名记录',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <Select allowClear placeholder="按班次筛选" style={{ width: 240 }}
                          value={classFilter} onChange={setClassFilter}
                          options={classOptions} />
                  <Permission required="project:training:enroll">
                    <Button type="primary" icon={<PlusOutlined />} onClick={() => {
                      enrollForm.resetFields();
                      setEnrollModal(true);
                    }}>新增报名</Button>
                  </Permission>
                  <Button icon={<ReloadOutlined />} onClick={loadEnrollments}>刷新</Button>
                </Space>
                <Table
                  size="small" rowKey="id" loading={loading} dataSource={enrollments}
                  columns={[
                    { title: '班次', dataIndex: 'class_name', width: 200 },
                    { title: '员工', dataIndex: 'employee_name', width: 140 },
                    { title: '报名时间', dataIndex: 'enrolled_at', width: 150,
                      render: (v: string) => dayjs(v).format('YYYY-MM-DD HH:mm') },
                    {
                      title: '状态', dataIndex: 'status', width: 100,
                      render: (v: string) => (
                        <Tag color={ENROLL_STATUS[v]?.color}>{ENROLL_STATUS[v]?.text}</Tag>
                      ),
                    },
                    { title: '成绩', dataIndex: 'score', width: 90, render: (v: any) => v ?? '-' },
                    {
                      title: '操作', width: 170, render: (_: any, row: any) => (
                        <Space>
                          {row.status === 'enrolled' && (
                            <Permission required="project:training:manage">
                              <a onClick={async () => {
                                await trainingApi.completeEnrollment(row.id, {});
                                after('已结业'); loadEnrollments(); loadStats();
                              }}>结业</a>
                            </Permission>
                          )}
                          {row.status === 'enrolled' && (
                            <Permission required="project:training:enroll">
                              <Popconfirm title="取消报名？" onConfirm={async () => {
                                await trainingApi.cancelEnrollment(row.id);
                                after('已取消'); loadEnrollments(); loadStats();
                              }}>
                                <a>取消</a>
                              </Popconfirm>
                            </Permission>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
        ]}
      />

      <Modal title={courseEdit ? '编辑课程' : '新建课程'} open={courseModal}
             onCancel={() => setCourseModal(false)} onOk={saveCourse} destroyOnClose>
        <Form form={courseForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!courseEdit} />
          </Form.Item>
          <Form.Item name="name" label="课程名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="category" label="类别"><Input /></Form.Item>
          <Form.Item name="duration_hours" label="课时"><InputNumber min={0} /></Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title="新建班次" open={classModal}
             onCancel={() => setClassModal(false)} onOk={saveClass} destroyOnClose>
        <Form form={classForm} layout="vertical">
          <Form.Item name="training_id" label="课程" rules={[{ required: true }]}>
            <Select options={courseOptions} />
          </Form.Item>
          <Form.Item name="name" label="班次名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Space size="middle">
            <Form.Item name="start_date" label="开始日期">
              <DatePicker style={{ width: 160 }} />
            </Form.Item>
            <Form.Item name="end_date" label="结束日期">
              <DatePicker style={{ width: 160 }} />
            </Form.Item>
          </Space>
          <Space size="middle">
            <Form.Item name="capacity" label="容量"><InputNumber min={1} /></Form.Item>
            <Form.Item name="instructor" label="讲师"><Input style={{ width: 160 }} /></Form.Item>
          </Space>
          <Form.Item name="location" label="地点"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="培训报名" open={enrollModal}
             onCancel={() => setEnrollModal(false)} onOk={saveEnrollment} destroyOnClose>
        <Form form={enrollForm} layout="vertical">
          <Form.Item name="class_id" label="班次" rules={[{ required: true }]}>
            <Select options={classOptions} />
          </Form.Item>
          <Form.Item name="employee_id" label="员工" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={userOptions} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default TrainingCenter;
