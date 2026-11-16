import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space,
  Statistic, Table, Tabs, Tag, Card, Row, Col, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined, CalculatorOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs from 'dayjs';
import Permission from '../../components/auth/Permission';
import { perfApi, requestApi } from '../../services/api';

const CALC_TYPES = [
  { label: '手工录入', value: 'manual' },
  { label: '工单解决数', value: 'request_resolved' },
  { label: '工单 SLA 符合率', value: 'request_sla' },
  { label: '薪资实发总额', value: 'payroll_net' },
  { label: '销售发票总额', value: 'sales_invoice_amount' },
];
const calcLabel = (v: string) => CALC_TYPES.find((x) => x.value === v)?.label || v;
const DIRECTION = [
  { label: '越高越好', value: 'up' },
  { label: '越低越好', value: 'down' },
];

const tabFromPath = (path: string) => {
  if (path.includes('/performance/reports')) return 'reports';
  if (path.includes('/performance/sla')) return 'sla';
  return 'measures';
};

const PerformanceCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [period, setPeriod] = useState(dayjs());
  const periodStr = period.format('YYYYMM');
  const [loading, setLoading] = useState(false);

  const [measures, setMeasures] = useState<any[]>([]);
  const [goals, setGoals] = useState<any[]>([]);
  const [achievements, setAchievements] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [reportDetail, setReportDetail] = useState<any>(null);
  const [criteria, setCriteria] = useState<any[]>([]);
  const [slaGoals, setSlaGoals] = useState<any[]>([]);
  const [slaMeasures, setSlaMeasures] = useState<any[]>([]);
  const [requestTypes, setRequestTypes] = useState<any[]>([]);

  const [measureModal, setMeasureModal] = useState(false);
  const [measureEdit, setMeasureEdit] = useState<any>(null);
  const [measureForm] = Form.useForm();
  const [goalModal, setGoalModal] = useState(false);
  const [goalEdit, setGoalEdit] = useState<any>(null);
  const [goalForm] = Form.useForm();
  const [reportModal, setReportModal] = useState(false);
  const [reportForm] = Form.useForm();
  const [criteriaModal, setCriteriaModal] = useState(false);
  const [criteriaEdit, setCriteriaEdit] = useState<any>(null);
  const [criteriaForm] = Form.useForm();
  const [slaGoalModal, setSlaGoalModal] = useState(false);
  const [slaGoalForm] = Form.useForm();
  const [manualModal, setManualModal] = useState<any>(null);
  const [manualForm] = Form.useForm();

  const measureOptions = useMemo(
    () => measures.map((m) => ({ label: `${m.name}（${m.code}）`, value: m.id })),
    [measures],
  );
  const criteriaOptions = useMemo(
    () => criteria.map((c) => ({ label: `${c.name}（${c.code}）`, value: c.id })),
    [criteria],
  );
  const requestTypeOptions = useMemo(
    () => requestTypes.map((t) => ({ label: t.name, value: t.id })),
    [requestTypes],
  );

  const after = (msg: string) => { message.success(msg); };

  const loadMeasures = async () => {
    setLoading(true);
    try {
      const [m, g, a] = await Promise.all([
        perfApi.measures(),
        perfApi.goals(),
        perfApi.achievements({ period: periodStr }),
      ]);
      setMeasures(m.data?.results || []);
      setGoals(g.data?.results || []);
      setAchievements(a.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载指标失败');
    } finally { setLoading(false); }
  };
  const loadReports = async () => {
    setLoading(true);
    try {
      const res = await perfApi.reports({ period: periodStr });
      setReports(res.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载绩效报表失败');
    } finally { setLoading(false); }
  };
  const loadSla = async () => {
    setLoading(true);
    try {
      const [c, g, m, t] = await Promise.all([
        perfApi.criteria(),
        perfApi.slaGoals(),
        perfApi.slaMeasures({ period: periodStr }),
        requestApi.types(),
      ]);
      setCriteria(c.data?.results || []);
      setSlaGoals(g.data?.results || []);
      setSlaMeasures(m.data?.results || []);
      setRequestTypes(t.data?.results || []);
    } catch (e: any) {
      message.error(e?.message || '加载 SLA 失败');
    } finally { setLoading(false); }
  };

  useEffect(() => {
    if (tab === 'measures') loadMeasures();
    if (tab === 'reports') loadReports();
    if (tab === 'sla') loadSla();
  }, [tab, periodStr]);

  const openMeasure = (row?: any) => {
    setMeasureEdit(row || null);
    measureForm.resetFields();
    if (row) measureForm.setFieldsValue(row);
    else measureForm.setFieldsValue({ calc_type: 'manual' });
    setMeasureModal(true);
  };
  const saveMeasure = async () => {
    const values = await measureForm.validateFields();
    try {
      if (measureEdit) await perfApi.updateMeasure(measureEdit.id, values);
      else await perfApi.createMeasure(values);
      setMeasureModal(false);
      after('指标已保存');
      loadMeasures();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const openGoal = (row?: any) => {
    setGoalEdit(row || null);
    goalForm.resetFields();
    if (row) goalForm.setFieldsValue({ ...row, measure_id: row.measure });
    else goalForm.setFieldsValue({ direction: 'up', weight: 1 });
    setGoalModal(true);
  };
  const saveGoal = async () => {
    const values = await goalForm.validateFields();
    try {
      if (goalEdit) await perfApi.updateGoal(goalEdit.id, values);
      else await perfApi.createGoal(values);
      setGoalModal(false);
      after('目标已保存');
      loadMeasures();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const computeAll = async () => {
    try {
      const res = await perfApi.computeAchievements({ period: periodStr });
      after(`已计算 ${res.data?.computed ?? 0} 个指标`);
      loadMeasures();
    } catch (e: any) { message.error(e?.message || '计算失败'); }
  };

  const openReport = async () => {
    reportForm.resetFields();
    setReportModal(true);
  };
  const createReport = async () => {
    const values = await reportForm.validateFields();
    try {
      await perfApi.createReport({ ...values, period: periodStr });
      setReportModal(false);
      after('绩效报表已生成');
      loadReports();
    } catch (e: any) { message.error(e?.message || '生成失败'); }
  };
  const showReport = async (row: any) => {
    try {
      const res = await perfApi.reportDetail(row.id);
      setReportDetail(res.data);
    } catch (e: any) { message.error(e?.message || '加载报表失败'); }
  };

  const openCriteria = (row?: any) => {
    setCriteriaEdit(row || null);
    criteriaForm.resetFields();
    if (row) criteriaForm.setFieldsValue(row);
    else criteriaForm.setFieldsValue({ response_hours: 8, resolve_hours: 48, target_percent: 95 });
    setCriteriaModal(true);
  };
  const saveCriteria = async () => {
    const values = await criteriaForm.validateFields();
    try {
      if (criteriaEdit) await perfApi.updateCriteria(criteriaEdit.id, values);
      else await perfApi.createCriteria(values);
      setCriteriaModal(false);
      after('SLA 标准已保存');
      loadSla();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const saveSlaGoal = async () => {
    const values = await slaGoalForm.validateFields();
    try {
      await perfApi.createSlaGoal(values);
      setSlaGoalModal(false);
      after('SLA 目标已保存');
      loadSla();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const calcSla = async () => {
    try {
      const res = await perfApi.calcSlaMeasures({ period: periodStr });
      after(`已计算 ${res.data?.computed ?? 0} 项 SLA`);
      loadSla();
    } catch (e: any) { message.error(e?.message || '计算失败'); }
  };

  const openManual = (row: any) => {
    setManualModal(row);
    manualForm.resetFields();
    manualForm.setFieldsValue({ value: row.value });
  };
  const saveManual = async () => {
    const values = await manualForm.validateFields();
    try {
      await perfApi.setAchievement({
        measure_id: manualModal.measure, period: periodStr, value: values.value,
      });
      setManualModal(null);
      after('实际值已保存');
      loadMeasures();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const toolbar = (
    <Space wrap>
      <DatePicker picker="month" value={period} onChange={(v) => v && setPeriod(v)} allowClear={false} />
      <Button icon={<ReloadOutlined />} onClick={() => {
        if (tab === 'measures') loadMeasures();
        if (tab === 'reports') loadReports();
        if (tab === 'sla') loadSla();
      }}>刷新</Button>
    </Space>
  );

  const measureTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Permission required="perf:measure:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openMeasure()}>新建指标</Button>
        </Permission>
        <Permission required="perf:report:manage">
          <Button icon={<CalculatorOutlined />} onClick={computeAll}>计算实际值</Button>
        </Permission>
        <Permission required="perf:goal:manage">
          <Button onClick={() => openGoal()}>新建目标</Button>
        </Permission>
      </Space>
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={measures} title={() => '指标定义'}
        columns={[
          { title: '编码', dataIndex: 'code', width: 120 },
          { title: '名称', dataIndex: 'name' },
          { title: '计算方式', dataIndex: 'calc_type', width: 150, render: calcLabel },
          { title: '单位', dataIndex: 'unit', width: 80 },
          {
            title: '操作', width: 140, render: (_: any, row: any) => (
              <Space>
                <Permission required="perf:measure:manage">
                  <a onClick={() => openMeasure(row)}>编辑</a>
                </Permission>
                <Permission required="perf:measure:manage">
                  <Popconfirm title="停用该指标？" onConfirm={async () => {
                    await perfApi.deleteMeasure(row.id); after('已停用'); loadMeasures();
                  }}>
                    <a>停用</a>
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        style={{ marginBottom: 24 }}
      />
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={goals} title={() => '绩效目标'}
        columns={[
          { title: '编码', dataIndex: 'code', width: 120 },
          { title: '名称', dataIndex: 'name' },
          { title: '指标', dataIndex: 'measure_name' },
          { title: '目标值', dataIndex: 'target_value', width: 100 },
          { title: '方向', dataIndex: 'direction_display', width: 100 },
          { title: '权重', dataIndex: 'weight', width: 80 },
          {
            title: '操作', width: 120, render: (_: any, row: any) => (
              <Space>
                <Permission required="perf:goal:manage">
                  <a onClick={() => openGoal(row)}>编辑</a>
                </Permission>
                <Permission required="perf:goal:manage">
                  <Popconfirm title="停用该目标？" onConfirm={async () => {
                    await perfApi.deleteGoal(row.id); after('已停用'); loadMeasures();
                  }}>
                    <a>停用</a>
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        style={{ marginBottom: 24 }}
      />
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={achievements} title={() => `实际值（${periodStr}）`}
        columns={[
          { title: '指标', dataIndex: 'measure_name' },
          { title: '编码', dataIndex: 'measure_code', width: 120 },
          { title: '实际值', dataIndex: 'value', width: 120 },
          { title: '单位', dataIndex: 'unit', width: 80 },
          {
            title: '操作', width: 100, render: (_: any, row: any) => (
              <Permission required="perf:report:manage">
                <a onClick={() => openManual(row)}>录入</a>
              </Permission>
            ),
          },
        ]}
      />
    </>
  );

  const reportTab = (
    <>
      <Space style={{ marginBottom: 12 }}>
        <Permission required="perf:report:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={openReport}>生成报表</Button>
        </Permission>
      </Space>
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={reports}
        columns={[
          { title: '编号', dataIndex: 'code', width: 160 },
          { title: '名称', dataIndex: 'name' },
          { title: '期间', dataIndex: 'period', width: 100 },
          { title: '综合得分', dataIndex: 'total_score', width: 110 },
          {
            title: '状态', dataIndex: 'status', width: 100, render: (v: string) => (
              <Tag color={v === 'completed' ? 'green' : 'default'}>
                {v === 'completed' ? '已完成' : '草稿'}
              </Tag>
            ),
          },
          { title: '完成时间', dataIndex: 'completed_at', width: 180,
            render: (v: string) => (v ? dayjs(v).format('YYYY-MM-DD HH:mm') : '-') },
          {
            title: '操作', width: 180, render: (_: any, row: any) => (
              <Space>
                <a onClick={() => showReport(row)}>明细</a>
                {row.status === 'draft' && (
                  <Permission required="perf:report:manage">
                    <Popconfirm title="完成报表后不可删除，确认？" onConfirm={async () => {
                      await perfApi.completeReport(row.id); after('报表已完成'); loadReports();
                    }}>
                      <a>完成</a>
                    </Popconfirm>
                  </Permission>
                )}
                {row.status === 'draft' && (
                  <Permission required="perf:report:manage">
                    <Popconfirm title="删除该草稿？" onConfirm={async () => {
                      await perfApi.deleteReport(row.id); after('已删除'); loadReports();
                    }}>
                      <a>删除</a>
                  </Popconfirm>
                  </Permission>
                )}
              </Space>
            ),
          },
        ]}
      />
    </>
  );

  const slaTab = (
    <>
      <Space style={{ marginBottom: 12 }} wrap>
        <Permission required="perf:sla:manage">
          <Button type="primary" icon={<PlusOutlined />} onClick={() => openCriteria()}>新建 SLA 标准</Button>
        </Permission>
        <Permission required="perf:sla:manage">
          <Button onClick={() => { slaGoalForm.resetFields(); setSlaGoalModal(true); }}>新建 SLA 目标</Button>
        </Permission>
        <Permission required="perf:sla:manage">
          <Button icon={<CalculatorOutlined />} onClick={calcSla}>计算符合率</Button>
        </Permission>
      </Space>
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={criteria} title={() => 'SLA 标准'}
        columns={[
          { title: '编码', dataIndex: 'code', width: 120 },
          { title: '名称', dataIndex: 'name' },
          { title: '响应时限(h)', dataIndex: 'response_hours', width: 120 },
          { title: '解决时限(h)', dataIndex: 'resolve_hours', width: 120 },
          { title: '目标达成率(%)', dataIndex: 'target_percent', width: 130 },
          {
            title: '操作', width: 140, render: (_: any, row: any) => (
              <Space>
                <Permission required="perf:sla:manage">
                  <a onClick={() => openCriteria(row)}>编辑</a>
                </Permission>
                <Permission required="perf:sla:manage">
                  <Popconfirm title="停用该标准？" onConfirm={async () => {
                    await perfApi.deleteCriteria(row.id); after('已停用'); loadSla();
                  }}>
                    <a>停用</a>
                  </Popconfirm>
                </Permission>
              </Space>
            ),
          },
        ]}
        style={{ marginBottom: 24 }}
      />
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={slaGoals} title={() => 'SLA 目标'}
        columns={[
          { title: '编码', dataIndex: 'code', width: 140 },
          { title: '名称', dataIndex: 'name' },
          { title: 'SLA 标准', dataIndex: 'criteria_name' },
          { title: '工单类型', dataIndex: 'request_type_name', render: (v: any) => v || '全部' },
          { title: '目标达成率(%)', dataIndex: 'target_percent', width: 130 },
          {
            title: '操作', width: 100, render: (_: any, row: any) => (
              <Permission required="perf:sla:manage">
                <Popconfirm title="停用该目标？" onConfirm={async () => {
                  await perfApi.deleteSlaGoal(row.id); after('已停用'); loadSla();
                }}>
                  <a>停用</a>
                </Popconfirm>
              </Permission>
            ),
          },
        ]}
        style={{ marginBottom: 24 }}
      />
      <Table
        size="small" rowKey="id" loading={loading} pagination={false}
        dataSource={slaMeasures} title={() => `符合率度量（${periodStr}）`}
        columns={[
          { title: 'SLA 目标', dataIndex: 'goal_code', width: 160 },
          { title: '名称', dataIndex: 'goal_name' },
          { title: '工单总数', dataIndex: 'total_count', width: 100 },
          { title: '时限内', dataIndex: 'within_count', width: 100 },
          { title: '符合率(%)', dataIndex: 'compliance_rate', width: 110 },
          {
            title: '达成', dataIndex: 'achieved', width: 90, render: (v: boolean) => (
              <Tag color={v ? 'green' : 'red'}>{v ? '达标' : '未达标'}</Tag>
            ),
          },
        ]}
      />
    </>
  );

  return (
    <div>
      <Card
        title="绩效与 SLA"
        extra={toolbar}
        style={{ marginBottom: 16 }}
      >
        <Tabs
          activeKey={tab}
          onChange={setTab}
          items={[
            { key: 'measures', label: '指标与目标', children: measureTab },
            { key: 'reports', label: '绩效报表', children: reportTab },
            { key: 'sla', label: 'SLA 度量', children: slaTab },
          ]}
        />
      </Card>

      <Modal title={measureEdit ? '编辑指标' : '新建指标'} open={measureModal}
             onCancel={() => setMeasureModal(false)} onOk={saveMeasure} destroyOnClose>
        <Form form={measureForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!measureEdit} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="calc_type" label="计算方式" rules={[{ required: true }]}>
            <Select options={CALC_TYPES} />
          </Form.Item>
          <Form.Item name="unit" label="单位"><Input /></Form.Item>
          <Form.Item name="description" label="说明"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={goalEdit ? '编辑目标' : '新建目标'} open={goalModal}
             onCancel={() => setGoalModal(false)} onOk={saveGoal} destroyOnClose>
        <Form form={goalForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!goalEdit} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="measure_id" label="指标" rules={[{ required: true }]}>
            <Select options={measureOptions} showSearch optionFilterProp="label" />
          </Form.Item>
          <Form.Item name="target_value" label="目标值" rules={[{ required: true }]}>
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="direction" label="方向" rules={[{ required: true }]}>
            <Select options={DIRECTION} />
          </Form.Item>
          <Form.Item name="weight" label="权重" rules={[{ required: true }]}>
            <InputNumber min={0.01} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title={`生成绩效报表（${periodStr}）`} open={reportModal}
             onCancel={() => setReportModal(false)} onOk={createReport} destroyOnClose>
        <Form form={reportForm} layout="vertical">
          <Form.Item name="name" label="报表名称">
            <Input placeholder={`${periodStr} 绩效报表`} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input.TextArea rows={2} /></Form.Item>
        </Form>
      </Modal>

      <Modal title={`SLA 标准${criteriaEdit ? '编辑' : '新建'}`} open={criteriaModal}
             onCancel={() => setCriteriaModal(false)} onOk={saveCriteria} destroyOnClose>
        <Form form={criteriaForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input disabled={!!criteriaEdit} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="response_hours" label="响应时限(h)" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="resolve_hours" label="解决时限(h)" rules={[{ required: true }]}>
            <InputNumber min={1} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="target_percent" label="目标达成率(%)" rules={[{ required: true }]}>
            <InputNumber min={0} max={100} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title="新建 SLA 目标" open={slaGoalModal}
             onCancel={() => setSlaGoalModal(false)} onOk={saveSlaGoal} destroyOnClose>
        <Form form={slaGoalForm} layout="vertical">
          <Form.Item name="code" label="编码" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="criteria_id" label="SLA 标准" rules={[{ required: true }]}>
            <Select options={criteriaOptions} />
          </Form.Item>
          <Form.Item name="request_type_id" label="工单类型（留空=全部）">
            <Select allowClear options={requestTypeOptions} />
          </Form.Item>
          <Form.Item name="target_percent" label="目标达成率(%)" rules={[{ required: true }]}>
            <InputNumber min={0} max={100} style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title={`录入实际值：${manualModal?.measure_name || ''}`} open={!!manualModal}
             onCancel={() => setManualModal(null)} onOk={saveManual} destroyOnClose>
        <Form form={manualForm} layout="vertical">
          <Form.Item name="value" label={`实际值（${periodStr}）`} rules={[{ required: true }]}>
            <InputNumber style={{ width: '100%' }} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={reportDetail ? `${reportDetail.code} ${reportDetail.name}` : '绩效报表'}
        open={!!reportDetail} footer={null} width={760}
        onCancel={() => setReportDetail(null)}
      >
        {reportDetail && (
          <>
            <Row gutter={16} style={{ marginBottom: 16 }}>
              <Col span={8}><Statistic title="期间" value={reportDetail.period} /></Col>
              <Col span={8}><Statistic title="综合得分" value={reportDetail.total_score} /></Col>
              <Col span={8}>
                <Statistic title="状态" value={reportDetail.status === 'completed' ? '已完成' : '草稿'} />
              </Col>
            </Row>
            <Table
              size="small" rowKey="id" pagination={false}
              dataSource={reportDetail.lines || []}
              columns={[
                { title: '目标', dataIndex: 'goal_name' },
                { title: '目标值', dataIndex: 'target_value', width: 100 },
                { title: '实际值', dataIndex: 'actual_value', width: 100 },
                { title: '得分', dataIndex: 'score', width: 90 },
                { title: '权重', dataIndex: 'weight', width: 80 },
              ]}
            />
          </>
        )}
      </Modal>
    </div>
  );
};

export default PerformanceCenter;
