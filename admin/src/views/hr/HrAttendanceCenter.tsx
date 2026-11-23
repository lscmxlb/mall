import React, { useEffect, useMemo, useState } from 'react';
import {
  Button, Card, Col, DatePicker, Descriptions, Form, Input, InputNumber, Modal,
  Popconfirm, Row, Select, Space, Table, Tabs, Tag, TimePicker, message,
} from 'antd';
import { PlusOutlined, ReloadOutlined } from '@ant-design/icons';
import { useLocation } from 'react-router-dom';
import dayjs, { Dayjs } from 'dayjs';
import Permission from '../../components/auth/Permission';
import { hrApi } from '../../services/api';

const ATT_STATUS: Record<string, { text: string; color: string }> = {
  normal: { text: '正常', color: 'green' },
  late: { text: '迟到', color: 'orange' },
  early: { text: '早退', color: 'orange' },
  late_early: { text: '迟到早退', color: 'red' },
  absent: { text: '缺勤', color: 'red' },
  leave: { text: '请假', color: 'blue' },
  missing: { text: '缺卡', color: 'gold' },
  rest: { text: '休息', color: 'default' },
};

const REQ_STATUS: Record<string, { text: string; color: string }> = {
  draft: { text: '草稿', color: 'default' },
  approved: { text: '已批准', color: 'green' },
  rejected: { text: '已驳回', color: 'red' },
  cancelled: { text: '已取消', color: 'default' },
};

const LEAVE_TYPES = [
  { label: '年假', value: 'annual' },
  { label: '病假', value: 'sick' },
  { label: '事假', value: 'personal' },
  { label: '婚假', value: 'marriage' },
  { label: '产假/陪产假', value: 'maternity' },
  { label: '丧假', value: 'bereavement' },
  { label: '其他', value: 'other' },
];

const OVERTIME_KINDS = [
  { label: '工作日', value: 'weekday' },
  { label: '休息日', value: 'weekend' },
  { label: '法定节假日', value: 'holiday' },
];

const money = (v: any) => `¥${Number(v || 0).toFixed(2)}`;

const timeToDayjs = (v?: string | null): Dayjs | undefined => {
  if (!v) return undefined;
  const [h, m] = v.split(':').map((n) => Number(n));
  if (Number.isNaN(h) || Number.isNaN(m)) return undefined;
  return dayjs().hour(h).minute(m).second(0);
};

const dtTime = (v?: string | null) => (v ? dayjs(v).format('MM-DD HH:mm') : '-');

const tabFromPath = (path: string) => {
  if (path.includes('/hr/schedule')) return 'schedule';
  if (path.includes('/hr/attendance')) return 'attendance';
  if (path.includes('/hr/summary')) return 'summary';
  if (path.includes('/hr/leave')) return 'leave';
  if (path.includes('/hr/overtime')) return 'overtime';
  if (path.includes('/hr/tax')) return 'tax';
  return 'shifts';
};

const HrAttendanceCenter: React.FC = () => {
  const location = useLocation();
  const [tab, setTab] = useState(tabFromPath(location.pathname));
  const [loading, setLoading] = useState(false);

  const [employees, setEmployees] = useState<any[]>([]);
  const [shifts, setShifts] = useState<any[]>([]);
  const [holidays, setHolidays] = useState<any[]>([]);
  const [holidayYear, setHolidayYear] = useState(dayjs().year());

  const [schedules, setSchedules] = useState<any[]>([]);
  const [scheduleCount, setScheduleCount] = useState(0);
  const [schedulePage, setSchedulePage] = useState(1);
  const [scheduleRange, setScheduleRange] = useState<[Dayjs, Dayjs]>([
    dayjs().startOf('month'), dayjs().endOf('month'),
  ]);

  const [atts, setAtts] = useState<any[]>([]);
  const [attCount, setAttCount] = useState(0);
  const [attPage, setAttPage] = useState(1);
  const [attRange, setAttRange] = useState<[Dayjs, Dayjs]>([
    dayjs().startOf('month'), dayjs().endOf('month'),
  ]);
  const [attStatus, setAttStatus] = useState<string | undefined>();

  const [summaries, setSummaries] = useState<any[]>([]);
  const [summaryCount, setSummaryCount] = useState(0);
  const [summaryPage, setSummaryPage] = useState(1);
  const [summaryPeriod, setSummaryPeriod] = useState(dayjs().format('YYYYMM'));

  const [leaves, setLeaves] = useState<any[]>([]);
  const [leaveCount, setLeaveCount] = useState(0);
  const [leavePage, setLeavePage] = useState(1);
  const [leaveStatus, setLeaveStatus] = useState<string | undefined>();

  const [overtimes, setOvertimes] = useState<any[]>([]);
  const [overtimeCount, setOvertimeCount] = useState(0);
  const [overtimePage, setOvertimePage] = useState(1);
  const [overtimeStatus, setOvertimeStatus] = useState<string | undefined>();

  const [taxProfiles, setTaxProfiles] = useState<any[]>([]);
  const [taxSearch, setTaxSearch] = useState('');

  const [shiftModal, setShiftModal] = useState(false);
  const [shiftEdit, setShiftEdit] = useState<any>(null);
  const [shiftForm] = Form.useForm();
  const [ruleForm] = Form.useForm();
  const [holidayModal, setHolidayModal] = useState(false);
  const [holidayForm] = Form.useForm();

  const [scheduleModal, setScheduleModal] = useState(false);
  const [scheduleForm] = Form.useForm();
  const [punchModal, setPunchModal] = useState(false);
  const [punchForm] = Form.useForm();
  const [genAttModal, setGenAttModal] = useState(false);
  const [genAttForm] = Form.useForm();

  const [leaveModal, setLeaveModal] = useState(false);
  const [leaveForm] = Form.useForm();
  const [overtimeModal, setOvertimeModal] = useState(false);
  const [overtimeForm] = Form.useForm();
  const [taxModal, setTaxModal] = useState(false);
  const [taxEmployee, setTaxEmployee] = useState<number | null>(null);
  const [taxForm] = Form.useForm();

  const employeeOptions = useMemo(
    () => employees.map((e) => ({ label: `${e.name}（${e.username}）`, value: e.id })),
    [employees],
  );
  const shiftOptions = useMemo(
    () => shifts.map((s) => ({ label: `${s.code} ${s.name}`, value: s.id })),
    [shifts],
  );

  const loadEmployees = async () => {
    try {
      const res = await hrApi.employees({ page: 1, page_size: 500 });
      setEmployees(res.data?.results || []);
    } catch { /* ignore */ }
  };
  const loadShifts = async () => {
    try {
      const res = await hrApi.shifts({ page: 1, page_size: 100 });
      setShifts(res.data?.results || []);
    } catch (e: any) { message.error(e?.message || '加载班次失败'); }
  };
  const loadRule = async () => {
    try {
      const res = await hrApi.attendanceRule();
      ruleForm.setFieldsValue(res.data);
    } catch (e: any) { message.error(e?.message || '加载考勤规则失败'); }
  };
  const loadHolidays = async (year = holidayYear) => {
    try {
      const res = await hrApi.holidays({ page: 1, page_size: 200, year });
      setHolidays(res.data?.results || []);
      setHolidayYear(year);
    } catch (e: any) { message.error(e?.message || '加载节假日失败'); }
  };
  const loadSchedules = async (p = schedulePage) => {
    setLoading(true);
    try {
      const res = await hrApi.shiftAssignments({
        page: p, page_size: 50,
        start: scheduleRange[0].format('YYYY-MM-DD'),
        end: scheduleRange[1].format('YYYY-MM-DD'),
      });
      setSchedules(res.data?.results || []);
      setScheduleCount(res.data?.count || 0);
      setSchedulePage(p);
    } catch (e: any) { message.error(e?.message || '加载排班失败'); }
    finally { setLoading(false); }
  };
  const loadAtts = async (p = attPage) => {
    setLoading(true);
    try {
      const res = await hrApi.attendanceRecords({
        page: p, page_size: 50, status: attStatus || undefined,
        start: attRange[0].format('YYYY-MM-DD'),
        end: attRange[1].format('YYYY-MM-DD'),
      });
      setAtts(res.data?.results || []);
      setAttCount(res.data?.count || 0);
      setAttPage(p);
    } catch (e: any) { message.error(e?.message || '加载考勤失败'); }
    finally { setLoading(false); }
  };
  const loadSummaries = async (p = summaryPage) => {
    setLoading(true);
    try {
      const res = await hrApi.attendanceSummary({
        page: p, page_size: 50, period: summaryPeriod,
      });
      setSummaries(res.data?.results || []);
      setSummaryCount(res.data?.count || 0);
      setSummaryPage(p);
    } catch (e: any) { message.error(e?.message || '加载月度汇总失败'); }
    finally { setLoading(false); }
  };
  const loadLeaves = async (p = leavePage) => {
    setLoading(true);
    try {
      const res = await hrApi.leaves({
        page: p, page_size: 50, status: leaveStatus || undefined,
      });
      setLeaves(res.data?.results || []);
      setLeaveCount(res.data?.count || 0);
      setLeavePage(p);
    } catch (e: any) { message.error(e?.message || '加载请假失败'); }
    finally { setLoading(false); }
  };
  const loadOvertimes = async (p = overtimePage) => {
    setLoading(true);
    try {
      const res = await hrApi.overtimes({
        page: p, page_size: 50, status: overtimeStatus || undefined,
      });
      setOvertimes(res.data?.results || []);
      setOvertimeCount(res.data?.count || 0);
      setOvertimePage(p);
    } catch (e: any) { message.error(e?.message || '加载加班失败'); }
    finally { setLoading(false); }
  };
  const loadTaxProfiles = async (q = taxSearch) => {
    setLoading(true);
    try {
      const res = await hrApi.taxProfiles({ page: 1, page_size: 500, q: q || undefined });
      setTaxProfiles(res.data?.results || []);
      setTaxSearch(q);
    } catch (e: any) { message.error(e?.message || '加载个税档案失败'); }
    finally { setLoading(false); }
  };

  useEffect(() => {
    loadEmployees();
    loadShifts();
    loadRule();
    loadHolidays(dayjs().year());
  }, []);

  useEffect(() => {
    if (tab === 'schedule') loadSchedules();
    if (tab === 'attendance') loadAtts();
    if (tab === 'summary') loadSummaries();
    if (tab === 'leave') loadLeaves();
    if (tab === 'overtime') loadOvertimes();
    if (tab === 'tax') loadTaxProfiles();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const refreshAll = () => {
    if (tab === 'shifts') { loadShifts(); loadRule(); loadHolidays(); }
    if (tab === 'schedule') loadSchedules();
    if (tab === 'attendance') loadAtts();
    if (tab === 'summary') loadSummaries();
    if (tab === 'leave') loadLeaves();
    if (tab === 'overtime') loadOvertimes();
    if (tab === 'tax') loadTaxProfiles();
  };

  /* ------------------------------ 班次 / 规则 / 节假日 ------------------------------ */
  const submitShift = async () => {
    const values = await shiftForm.validateFields();
    const payload = {
      ...values,
      start_time: values.start_time ? values.start_time.format('HH:mm:ss') : undefined,
      end_time: values.end_time ? values.end_time.format('HH:mm:ss') : undefined,
    };
    try {
      if (shiftEdit) await hrApi.updateShift(shiftEdit.id, payload);
      else await hrApi.createShift(payload);
      message.success('已保存');
      setShiftModal(false); setShiftEdit(null); shiftForm.resetFields();
      loadShifts();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const submitRule = async () => {
    const values = await ruleForm.validateFields();
    try {
      const res = await hrApi.updateAttendanceRule(values);
      ruleForm.setFieldsValue(res.data);
      message.success('考勤规则已保存');
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const submitHoliday = async () => {
    const values = await holidayForm.validateFields();
    try {
      await hrApi.createHoliday({
        ...values,
        date: values.date.format('YYYY-MM-DD'),
      });
      message.success('已保存');
      setHolidayModal(false); holidayForm.resetFields();
      loadHolidays();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  /* ------------------------------ 排班 ------------------------------ */
  const submitSchedule = async () => {
    const values = await scheduleForm.validateFields();
    try {
      await hrApi.createShiftAssignment({
        employee_id: values.employee_id,
        date: values.date.format('YYYY-MM-DD'),
        shift_id: values.shift_id ?? null,
        note: values.note || '',
      });
      message.success('已排班');
      setScheduleModal(false); scheduleForm.resetFields();
      loadSchedules();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const deleteSchedule = async (row: any) => {
    try {
      await hrApi.deleteShiftAssignment(row.id);
      message.success('已删除排班');
      loadSchedules();
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };

  /* ------------------------------ 打卡 / 汇总 ------------------------------ */
  const submitPunch = async () => {
    const values = await punchForm.validateFields();
    const day: Dayjs = values.date;
    const combine = (t?: Dayjs) => (t
      ? day.hour(t.hour()).minute(t.minute()).second(0).format('YYYY-MM-DDTHH:mm:ss')
      : undefined);
    const payload: any = {
      employee_id: values.employee_id,
      date: day.format('YYYY-MM-DD'),
      shift_id: values.shift_id ?? null,
      source: values.source || 'manual',
      note: values.note || '',
    };
    if (values.check_in) payload.check_in = combine(values.check_in);
    if (values.check_out) payload.check_out = combine(values.check_out);
    try {
      const res = await hrApi.punch(payload);
      message.success(`已登记，考勤状态：${ATT_STATUS[res.data?.status]?.text || res.data?.status}`);
      setPunchModal(false); punchForm.resetFields();
      loadAtts();
    } catch (e: any) { message.error(e?.message || '登记失败'); }
  };

  const submitGenerateAtt = async () => {
    const values = await genAttForm.validateFields();
    try {
      const res = await hrApi.generateAttendance({
        start: values.range[0].format('YYYY-MM-DD'),
        end: values.range[1].format('YYYY-MM-DD'),
      });
      message.success(`已生成 ${res.data?.created ?? 0} 条，更新 ${res.data?.updated ?? 0} 条`);
      setGenAttModal(false); genAttForm.resetFields();
      loadAtts();
    } catch (e: any) { message.error(e?.message || '生成失败'); }
  };

  const generateSummary = async () => {
    const period = summaryPeriod.trim();
    if (!/^\d{6}$/.test(period)) { message.error('期间格式应为 YYYYMM'); return; }
    try {
      const res = await hrApi.generateAttendanceSummary({ period });
      message.success(`已汇总 ${res.data?.count ?? 0} 人`);
      loadSummaries(1);
    } catch (e: any) { message.error(e?.message || '汇总失败'); }
  };

  /* ------------------------------ 请假 / 加班 ------------------------------ */
  const submitLeave = async () => {
    const values = await leaveForm.validateFields();
    try {
      await hrApi.createLeave({
        employee_id: values.employee_id,
        leave_type: values.leave_type,
        start_at: values.start_at.format('YYYY-MM-DDTHH:mm:ss'),
        end_at: values.end_at.format('YYYY-MM-DDTHH:mm:ss'),
        days: values.days,
        reason: values.reason || '',
      });
      message.success('已提交');
      setLeaveModal(false); leaveForm.resetFields();
      loadLeaves(1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const leaveAction = async (row: any, action: string) => {
    try {
      await hrApi.leaveAction(row.id, action);
      message.success('操作成功');
      loadLeaves();
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };

  const submitOvertime = async () => {
    const values = await overtimeForm.validateFields();
    try {
      await hrApi.createOvertime({
        employee_id: values.employee_id,
        date: values.date.format('YYYY-MM-DD'),
        start_time: values.start_time.format('HH:mm:ss'),
        end_time: values.end_time.format('HH:mm:ss'),
        hours: values.hours,
        kind: values.kind,
        reason: values.reason || '',
      });
      message.success('已提交');
      setOvertimeModal(false); overtimeForm.resetFields();
      loadOvertimes(1);
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  const overtimeAction = async (row: any, action: string) => {
    try {
      await hrApi.overtimeAction(row.id, action);
      message.success('操作成功');
      loadOvertimes();
    } catch (e: any) { message.error(e?.message || '操作失败'); }
  };

  /* ------------------------------ 个税档案 ------------------------------ */
  const openTax = async (employeeId: number) => {
    setTaxEmployee(employeeId);
    setTaxModal(true);
    taxForm.resetFields();
    try {
      const res = await hrApi.taxProfile(employeeId);
      taxForm.setFieldsValue(res.data);
    } catch (e: any) { message.error(e?.message || '加载档案失败'); }
  };

  const submitTax = async () => {
    if (!taxEmployee) return;
    const values = await taxForm.validateFields();
    try {
      await hrApi.saveTaxProfile(taxEmployee, values);
      message.success('已保存');
      setTaxModal(false); setTaxEmployee(null); taxForm.resetFields();
      loadTaxProfiles();
    } catch (e: any) { message.error(e?.message || '保存失败'); }
  };

  /* ------------------------------ 列定义 ------------------------------ */
  const shiftColumns = [
    { title: '编码', dataIndex: 'code', width: 100 },
    { title: '名称', dataIndex: 'name' },
    { title: '上班', dataIndex: 'start_time', width: 90 },
    { title: '下班', dataIndex: 'end_time', width: 90 },
    { title: '跨天', dataIndex: 'is_cross_day', width: 70,
      render: (v: boolean) => (v ? <Tag color="purple">跨天</Tag> : '-') },
    { title: '休息(分)', dataIndex: 'break_minutes', width: 90 },
    { title: '迟到宽限', dataIndex: 'late_grace_minutes', width: 90 },
    { title: '早退宽限', dataIndex: 'early_grace_minutes', width: 90 },
    { title: '状态', dataIndex: 'is_active', width: 80,
      render: (v: boolean) => (v ? <Tag color="green">启用</Tag> : <Tag>停用</Tag>) },
    {
      title: '操作', width: 150,
      render: (_: any, row: any) => (
        <Permission required="hr:attendance:manage">
          <Space>
            <Button size="small" onClick={() => {
              setShiftEdit(row);
              shiftForm.setFieldsValue({
                ...row,
                start_time: timeToDayjs(row.start_time),
                end_time: timeToDayjs(row.end_time),
              });
              setShiftModal(true);
            }}>编辑</Button>
            <Popconfirm title="停用该班次？" onConfirm={async () => {
              try { await hrApi.deleteShift(row.id); message.success('已停用'); loadShifts(); }
              catch (e: any) { message.error(e?.message || '操作失败'); }
            }}>
              <Button size="small" danger>停用</Button>
            </Popconfirm>
          </Space>
        </Permission>
      ),
    },
  ];

  const holidayColumns = [
    { title: '日期', dataIndex: 'date', width: 120 },
    { title: '名称', dataIndex: 'name' },
    { title: '类型', dataIndex: 'kind_display', width: 100,
      render: (_: string, row: any) => (row.kind === 'workday'
        ? <Tag color="blue">调休上班</Tag> : <Tag color="red">节假日</Tag>) },
    {
      title: '操作', width: 90,
      render: (_: any, row: any) => (
        <Permission required="hr:attendance:manage">
          <Popconfirm title="删除该节假日？" onConfirm={async () => {
            try { await hrApi.deleteHoliday(row.id); message.success('已删除'); loadHolidays(); }
            catch (e: any) { message.error(e?.message || '删除失败'); }
          }}>
            <Button size="small" danger>删除</Button>
          </Popconfirm>
        </Permission>
      ),
    },
  ];

  const scheduleColumns = [
    { title: '日期', dataIndex: 'date', width: 120 },
    { title: '员工', dataIndex: 'employee_name', width: 140 },
    { title: '班次', width: 220,
      render: (_: any, row: any) => (row.shift
        ? `${row.shift_code} ${row.shift_name}` : <Tag color="default">休息</Tag>) },
    { title: '备注', dataIndex: 'note' },
    {
      title: '操作', width: 90,
      render: (_: any, row: any) => (
        <Permission required="hr:attendance:manage">
          <Popconfirm title="删除该排班？" onConfirm={() => deleteSchedule(row)}>
            <Button size="small" danger>删除</Button>
          </Popconfirm>
        </Permission>
      ),
    },
  ];

  const attColumns = [
    { title: '日期', dataIndex: 'date', width: 110 },
    { title: '员工', dataIndex: 'employee_name', width: 120 },
    { title: '班次', dataIndex: 'shift_code', width: 100, render: (v: string) => v || '-' },
    { title: '上班打卡', dataIndex: 'check_in', width: 120,
      render: (v: string) => dtTime(v) },
    { title: '下班打卡', dataIndex: 'check_out', width: 120,
      render: (v: string) => dtTime(v) },
    { title: '状态', dataIndex: 'status', width: 100,
      render: (v: string) => {
        const cfg = ATT_STATUS[v] || { text: v, color: 'default' };
        return <Tag color={cfg.color}>{cfg.text}</Tag>;
      } },
    { title: '迟到(分)', dataIndex: 'late_minutes', width: 85 },
    { title: '早退(分)', dataIndex: 'early_minutes', width: 85 },
    { title: '工时(分)', dataIndex: 'work_minutes', width: 85 },
    { title: '延长(分)', dataIndex: 'overtime_minutes', width: 85 },
    { title: '来源', dataIndex: 'source_display', width: 80 },
  ];

  const summaryColumns = [
    { title: '员工', dataIndex: 'employee_name', width: 120 },
    { title: '期间', dataIndex: 'period', width: 90 },
    { title: '应出勤', dataIndex: 'work_days', width: 80 },
    { title: '实际出勤', dataIndex: 'actual_days', width: 90 },
    { title: '迟到次数', dataIndex: 'late_count', width: 85 },
    { title: '迟到分钟', dataIndex: 'late_minutes', width: 85 },
    { title: '早退次数', dataIndex: 'early_count', width: 85 },
    { title: '缺勤(天)', dataIndex: 'absent_days', width: 85 },
    { title: '请假(天)', dataIndex: 'leave_days', width: 85 },
    { title: '缺卡', dataIndex: 'missing_count', width: 70 },
    { title: '加班(时)', dataIndex: 'overtime_hours', width: 85 },
    { title: '平日加班', dataIndex: 'weekday_overtime_hours', width: 90 },
    { title: '休息日加班', dataIndex: 'weekend_overtime_hours', width: 100 },
    { title: '节假日加班', dataIndex: 'holiday_overtime_hours', width: 100 },
  ];

  const leaveColumns = [
    { title: '员工', dataIndex: 'employee_name', width: 120 },
    { title: '类型', dataIndex: 'leave_type_display', width: 110 },
    { title: '开始', dataIndex: 'start_at', width: 130,
      render: (v: string) => dtTime(v) },
    { title: '结束', dataIndex: 'end_at', width: 130,
      render: (v: string) => dtTime(v) },
    { title: '天数', dataIndex: 'days', width: 80 },
    { title: '事由', dataIndex: 'reason' },
    { title: '状态', dataIndex: 'status', width: 90,
      render: (v: string) => {
        const cfg = REQ_STATUS[v] || { text: v, color: 'default' };
        return <Tag color={cfg.color}>{cfg.text}</Tag>;
      } },
    { title: '审批人', dataIndex: 'approved_by_name', width: 100 },
    {
      title: '操作', width: 190,
      render: (_: any, row: any) => (
        <Permission required="hr:leave:approve">
          {row.status === 'draft' && (
            <Space>
              <Button size="small" type="primary" onClick={() => leaveAction(row, 'approve')}>
                批准
              </Button>
              <Button size="small" danger onClick={() => leaveAction(row, 'reject')}>驳回</Button>
              <Button size="small" onClick={() => leaveAction(row, 'cancel')}>取消</Button>
            </Space>
          )}
          {row.status === 'approved' && (
            <Button size="small" onClick={() => leaveAction(row, 'cancel')}>取消</Button>
          )}
        </Permission>
      ),
    },
  ];

  const overtimeColumns = [
    { title: '员工', dataIndex: 'employee_name', width: 120 },
    { title: '日期', dataIndex: 'date', width: 110 },
    { title: '开始', dataIndex: 'start_time', width: 90 },
    { title: '结束', dataIndex: 'end_time', width: 90 },
    { title: '小时', dataIndex: 'hours', width: 70 },
    { title: '类别', dataIndex: 'kind_display', width: 100,
      render: (v: string, row: any) => {
        const color = row.kind === 'holiday' ? 'red' : row.kind === 'weekend' ? 'orange' : 'blue';
        return <Tag color={color}>{v}</Tag>;
      } },
    { title: '事由', dataIndex: 'reason' },
    { title: '状态', dataIndex: 'status', width: 90,
      render: (v: string) => {
        const cfg = REQ_STATUS[v] || { text: v, color: 'default' };
        return <Tag color={cfg.color}>{cfg.text}</Tag>;
      } },
    {
      title: '操作', width: 190,
      render: (_: any, row: any) => (
        <Permission required="hr:overtime:approve">
          {row.status === 'draft' && (
            <Space>
              <Button size="small" type="primary" onClick={() => overtimeAction(row, 'approve')}>
                批准
              </Button>
              <Button size="small" danger onClick={() => overtimeAction(row, 'reject')}>驳回</Button>
              <Button size="small" onClick={() => overtimeAction(row, 'cancel')}>取消</Button>
            </Space>
          )}
          {row.status === 'approved' && (
            <Button size="small" onClick={() => overtimeAction(row, 'cancel')}>取消</Button>
          )}
        </Permission>
      ),
    },
  ];

  const taxColumns = [
    { title: '员工', dataIndex: 'employee_name', width: 130 },
    { title: '起征点', dataIndex: 'tax_threshold', width: 100,
      render: (v: any) => (v === undefined ? money(5000) : money(v)) },
    { title: '子女教育', dataIndex: 'children_education', width: 100,
      render: (v: any) => money(v) },
    { title: '继续教育', dataIndex: 'continuing_education', width: 100,
      render: (v: any) => money(v) },
    { title: '大病医疗', dataIndex: 'serious_illness', width: 100,
      render: (v: any) => money(v) },
    { title: '住房贷款', dataIndex: 'housing_loan_interest', width: 100,
      render: (v: any) => money(v) },
    { title: '住房租金', dataIndex: 'housing_rent', width: 100,
      render: (v: any) => money(v) },
    { title: '赡养老人', dataIndex: 'elderly_care', width: 100,
      render: (v: any) => money(v) },
    { title: '婴幼儿照护', dataIndex: 'infant_care', width: 110,
      render: (v: any) => money(v) },
    { title: '每月专项合计', dataIndex: 'monthly_special_deduction', width: 130,
      render: (v: any) => <Tag color="blue">{money(v)}</Tag> },
    {
      title: '操作', width: 90,
      render: (_: any, row: any) => (
        <Permission required="hr:tax:manage">
          <Button size="small" onClick={() => openTax(row.employee)}>维护</Button>
        </Permission>
      ),
    },
  ];

  /* 个税档案：员工 + 已有档案合并展示 */
  const taxRows = useMemo(() => {
    const map = new Map<number, any>();
    taxProfiles.forEach((p) => map.set(p.employee, p));
    const q = taxSearch.trim().toLowerCase();
    return employees
      .filter((e) => !q
        || String(e.name || '').toLowerCase().includes(q)
        || String(e.username || '').toLowerCase().includes(q))
      .map((e) => (map.get(e.id)
        ? { ...map.get(e.id), employee_name: map.get(e.id).employee_name || e.name }
        : {
          employee: e.id, employee_name: e.name, tax_threshold: '5000.00',
          children_education: '0.00', continuing_education: '0.00',
          serious_illness: '0.00', housing_loan_interest: '0.00',
          housing_rent: '0.00', elderly_care: '0.00', infant_care: '0.00',
          monthly_special_deduction: '0.00',
        }));
  }, [employees, taxProfiles, taxSearch]);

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
            key: 'shifts', label: '班次与规则',
            children: (
              <>
                <Row gutter={16}>
                  <Col span={16}>
                    <Card
                      size="small" title="班次"
                      extra={(
                        <Permission required="hr:attendance:manage">
                          <Button size="small" type="primary" icon={<PlusOutlined />}
                            onClick={() => {
                              setShiftEdit(null); shiftForm.resetFields();
                              shiftForm.setFieldsValue({
                                break_minutes: 0, late_grace_minutes: 0,
                                early_grace_minutes: 0, is_active: true,
                              });
                              setShiftModal(true);
                            }}>
                            新增班次
                          </Button>
                        </Permission>
                      )}
                    >
                      <Table rowKey="id" size="small" loading={loading}
                        columns={shiftColumns} dataSource={shifts} pagination={false} />
                    </Card>
                  </Col>
                  <Col span={8}>
                    <Card size="small" title="考勤规则" style={{ marginBottom: 16 }}>
                      <Form form={ruleForm} layout="vertical">
                        <Form.Item name="standard_days" label="月标准出勤天数"
                          rules={[{ required: true }]}>
                          <InputNumber min={1} max={31} step={0.25}
                            style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item name="daily_hours" label="日标准工时"
                          rules={[{ required: true }]}>
                          <InputNumber min={1} max={24} step={0.5} style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item name="weekday_multiplier" label="工作日加班倍数">
                          <InputNumber min={1} step={0.5} style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item name="weekend_multiplier" label="休息日加班倍数">
                          <InputNumber min={1} step={0.5} style={{ width: '100%' }} />
                        </Form.Item>
                        <Form.Item name="holiday_multiplier" label="节假日加班倍数">
                          <InputNumber min={1} step={0.5} style={{ width: '100%' }} />
                        </Form.Item>
                        <Permission required="hr:attendance:manage">
                          <Button type="primary" onClick={submitRule}>保存规则</Button>
                        </Permission>
                      </Form>
                    </Card>
                  </Col>
                </Row>
                <Card
                  size="small" title="节假日 / 调休" style={{ marginTop: 16 }}
                  extra={(
                    <Space>
                      <DatePicker picker="year" allowClear={false}
                        value={dayjs(`${holidayYear}-01-01`)}
                        onChange={(d) => d && loadHolidays(d.year())} />
                      <Permission required="hr:attendance:manage">
                        <Button size="small" type="primary" icon={<PlusOutlined />}
                          onClick={() => {
                            holidayForm.resetFields();
                            holidayForm.setFieldsValue({ kind: 'holiday' });
                            setHolidayModal(true);
                          }}>
                          新增
                        </Button>
                      </Permission>
                    </Space>
                  )}
                >
                  <Table rowKey="id" size="small" loading={loading}
                    columns={holidayColumns} dataSource={holidays}
                    pagination={{ pageSize: 12 }} />
                </Card>
              </>
            ),
          },
          {
            key: 'schedule', label: '排班',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <DatePicker.RangePicker value={scheduleRange}
                    onChange={(v) => v && setScheduleRange(v as [Dayjs, Dayjs])}
                    allowClear={false} />
                  <Button onClick={() => loadSchedules(1)}>查询</Button>
                  <Permission required="hr:attendance:manage">
                    <Button type="primary" icon={<PlusOutlined />}
                      onClick={() => {
                        scheduleForm.resetFields();
                        scheduleForm.setFieldsValue({ date: dayjs() });
                        setScheduleModal(true);
                      }}>
                      新增排班
                    </Button>
                  </Permission>
                </Space>
                <Table rowKey="id" size="small" loading={loading}
                  columns={scheduleColumns} dataSource={schedules}
                  pagination={{ current: schedulePage, total: scheduleCount, pageSize: 50,
                    onChange: loadSchedules }} />
              </>
            ),
          },
          {
            key: 'attendance', label: '打卡记录',
            children: (
              <>
                <Space style={{ marginBottom: 12 }} wrap>
                  <DatePicker.RangePicker value={attRange}
                    onChange={(v) => v && setAttRange(v as [Dayjs, Dayjs])}
                    allowClear={false} />
                  <Select allowClear placeholder="考勤状态" style={{ width: 130 }}
                    value={attStatus} onChange={setAttStatus}
                    options={Object.entries(ATT_STATUS).map(([value, cfg]) => ({
                      label: cfg.text, value,
                    }))} />
                  <Button onClick={() => loadAtts(1)}>查询</Button>
                  <Permission required="hr:attendance:manage">
                    <Button type="primary" icon={<PlusOutlined />}
                      onClick={() => {
                        punchForm.resetFields();
                        punchForm.setFieldsValue({ date: dayjs(), source: 'manual' });
                        setPunchModal(true);
                      }}>
                      打卡登记
                    </Button>
                    <Button onClick={() => {
                      genAttForm.resetFields();
                      genAttForm.setFieldsValue({ range: attRange });
                      setGenAttModal(true);
                    }}>
                      生成考勤
                    </Button>
                  </Permission>
                </Space>
                <Table rowKey="id" size="small" loading={loading}
                  columns={attColumns} dataSource={atts}
                  pagination={{ current: attPage, total: attCount, pageSize: 50,
                    onChange: loadAtts }} />
              </>
            ),
          },
          {
            key: 'summary', label: '月度汇总',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Input value={summaryPeriod} style={{ width: 120 }}
                    placeholder="YYYYMM"
                    onChange={(e) => setSummaryPeriod(e.target.value)} />
                  <Button onClick={() => loadSummaries(1)}>查询</Button>
                  <Permission required="hr:attendance:manage">
                    <Button type="primary" onClick={generateSummary}>生成汇总</Button>
                  </Permission>
                </Space>
                <Table rowKey="id" size="small" loading={loading} scroll={{ x: 1300 }}
                  columns={summaryColumns} dataSource={summaries}
                  pagination={{ current: summaryPage, total: summaryCount, pageSize: 50,
                    onChange: loadSummaries }} />
              </>
            ),
          },
          {
            key: 'leave', label: '请假',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Select allowClear placeholder="状态" style={{ width: 120 }}
                    value={leaveStatus} onChange={setLeaveStatus}
                    options={Object.entries(REQ_STATUS).map(([value, cfg]) => ({
                      label: cfg.text, value,
                    }))} />
                  <Button onClick={() => loadLeaves(1)}>查询</Button>
                  <Permission required="hr:leave:manage">
                    <Button type="primary" icon={<PlusOutlined />}
                      onClick={() => {
                        leaveForm.resetFields();
                        leaveForm.setFieldsValue({ leave_type: 'personal', days: 1 });
                        setLeaveModal(true);
                      }}>
                      新增请假
                    </Button>
                  </Permission>
                </Space>
                <Table rowKey="id" size="small" loading={loading}
                  columns={leaveColumns} dataSource={leaves}
                  pagination={{ current: leavePage, total: leaveCount, pageSize: 50,
                    onChange: loadLeaves }} />
              </>
            ),
          },
          {
            key: 'overtime', label: '加班',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Select allowClear placeholder="状态" style={{ width: 120 }}
                    value={overtimeStatus} onChange={setOvertimeStatus}
                    options={Object.entries(REQ_STATUS).map(([value, cfg]) => ({
                      label: cfg.text, value,
                    }))} />
                  <Button onClick={() => loadOvertimes(1)}>查询</Button>
                  <Permission required="hr:overtime:manage">
                    <Button type="primary" icon={<PlusOutlined />}
                      onClick={() => {
                        overtimeForm.resetFields();
                        overtimeForm.setFieldsValue({ date: dayjs(), kind: 'weekday', hours: 2 });
                        setOvertimeModal(true);
                      }}>
                      新增加班
                    </Button>
                  </Permission>
                </Space>
                <Table rowKey="id" size="small" loading={loading}
                  columns={overtimeColumns} dataSource={overtimes}
                  pagination={{ current: overtimePage, total: overtimeCount, pageSize: 50,
                    onChange: loadOvertimes }} />
              </>
            ),
          },
          {
            key: 'tax', label: '个税专项扣除',
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Input.Search placeholder="按员工搜索" allowClear style={{ width: 220 }}
                    value={taxSearch}
                    onChange={(e) => setTaxSearch(e.target.value)}
                    onSearch={(v) => loadTaxProfiles(v)} />
                </Space>
                <Table rowKey="employee" size="small" loading={loading} scroll={{ x: 1300 }}
                  columns={taxColumns} dataSource={taxRows} pagination={{ pageSize: 50 }} />
                <div style={{ color: '#888', marginTop: 8 }}>
                  专项附加扣除按月累计，个税按累计预扣法计算；生成薪资单勾选“计算个税”后自动扣缴。
                </div>
              </>
            ),
          },
        ]}
      />

      <Modal title={shiftEdit ? '编辑班次' : '新增班次'} open={shiftModal}
        onCancel={() => { setShiftModal(false); setShiftEdit(null); }} onOk={submitShift}
        destroyOnClose>
        <Form form={shiftForm} layout="vertical">
          <Form.Item name="code" label="班次编码" rules={[{ required: true }]}>
            <Input placeholder="如 DAY" disabled={!!shiftEdit} />
          </Form.Item>
          <Form.Item name="name" label="班次名称" rules={[{ required: true }]}>
            <Input placeholder="如 常白班" />
          </Form.Item>
          <Form.Item name="start_time" label="上班时间" rules={[{ required: true }]}>
            <TimePicker style={{ width: '100%' }} format="HH:mm" />
          </Form.Item>
          <Form.Item name="end_time" label="下班时间" rules={[{ required: true }]}>
            <TimePicker style={{ width: '100%' }} format="HH:mm" />
          </Form.Item>
          <Form.Item name="break_minutes" label="休息分钟">
            <InputNumber min={0} max={1440} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="late_grace_minutes" label="迟到宽限（分钟）">
            <InputNumber min={0} max={600} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="early_grace_minutes" label="早退宽限（分钟）">
            <InputNumber min={0} max={600} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="note" label="说明"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="新增节假日" open={holidayModal}
        onCancel={() => setHolidayModal(false)} onOk={submitHoliday} destroyOnClose>
        <Form form={holidayForm} layout="vertical">
          <Form.Item name="date" label="日期" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input placeholder="如 春节 / 调休上班" />
          </Form.Item>
          <Form.Item name="kind" label="类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '节假日（休息）', value: 'holiday' },
              { label: '调休上班（工作日）', value: 'workday' },
            ]} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal title="新增排班" open={scheduleModal}
        onCancel={() => setScheduleModal(false)} onOk={submitSchedule} destroyOnClose>
        <Form form={scheduleForm} layout="vertical">
          <Form.Item name="employee_id" label="员工" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={employeeOptions} />
          </Form.Item>
          <Form.Item name="date" label="日期" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="shift_id" label="班次（留空表示休息）">
            <Select allowClear options={shiftOptions} placeholder="休息" />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="打卡登记" open={punchModal}
        onCancel={() => setPunchModal(false)} onOk={submitPunch} destroyOnClose>
        <Form form={punchForm} layout="vertical">
          <Form.Item name="employee_id" label="员工" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={employeeOptions} />
          </Form.Item>
          <Form.Item name="date" label="日期" rules={[{ required: true }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="shift_id" label="班次（留空按排班）">
            <Select allowClear options={shiftOptions} />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="check_in" label="上班打卡">
                <TimePicker style={{ width: '100%' }} format="HH:mm" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="check_out" label="下班打卡">
                <TimePicker style={{ width: '100%' }} format="HH:mm" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="source" label="来源">
            <Select options={[
              { label: '手工', value: 'manual' },
              { label: '导入', value: 'import' },
              { label: '考勤机', value: 'device' },
            ]} />
          </Form.Item>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="生成考勤记录" open={genAttModal}
        onCancel={() => setGenAttModal(false)} onOk={submitGenerateAtt} destroyOnClose>
        <Form form={genAttForm} layout="vertical">
          <Form.Item name="range" label="日期范围" rules={[{ required: true }]}>
            <DatePicker.RangePicker style={{ width: '100%' }} />
          </Form.Item>
          <div style={{ color: '#888' }}>
            按排班自动生成记录，并根据打卡时间判定迟到/早退/缺卡/缺勤；已存在的记录会重新计算。
          </div>
        </Form>
      </Modal>

      <Modal title="新增请假" open={leaveModal}
        onCancel={() => setLeaveModal(false)} onOk={submitLeave} destroyOnClose>
        <Form form={leaveForm} layout="vertical">
          <Form.Item name="employee_id" label="员工" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={employeeOptions} />
          </Form.Item>
          <Form.Item name="leave_type" label="请假类型" rules={[{ required: true }]}>
            <Select options={LEAVE_TYPES} />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="start_at" label="开始" rules={[{ required: true }]}>
                <DatePicker showTime style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_at" label="结束" rules={[{ required: true }]}>
                <DatePicker showTime style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="days" label="请假天数" rules={[{ required: true }]}>
            <InputNumber min={0.5} step={0.5} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="reason" label="事由"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="新增加班" open={overtimeModal}
        onCancel={() => setOvertimeModal(false)} onOk={submitOvertime} destroyOnClose>
        <Form form={overtimeForm} layout="vertical">
          <Form.Item name="employee_id" label="员工" rules={[{ required: true }]}>
            <Select showSearch optionFilterProp="label" options={employeeOptions} />
          </Form.Item>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="date" label="加班日期" rules={[{ required: true }]}>
                <DatePicker style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="kind" label="加班类别" rules={[{ required: true }]}>
                <Select options={OVERTIME_KINDS} />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={12}>
            <Col span={12}>
              <Form.Item name="start_time" label="开始" rules={[{ required: true }]}>
                <TimePicker style={{ width: '100%' }} format="HH:mm" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_time" label="结束" rules={[{ required: true }]}>
                <TimePicker style={{ width: '100%' }} format="HH:mm" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="hours" label="加班小时" rules={[{ required: true }]}>
            <InputNumber min={0.5} step={0.5} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="reason" label="事由"><Input /></Form.Item>
        </Form>
      </Modal>

      <Modal title="个税专项附加扣除" open={taxModal} width={720}
        onCancel={() => { setTaxModal(false); setTaxEmployee(null); }} onOk={submitTax}
        destroyOnClose>
        <Form form={taxForm} layout="vertical">
          <Descriptions size="small" column={2} style={{ marginBottom: 12 }}>
            <Descriptions.Item label="员工">
              {employeeOptions.find((e) => e.value === taxEmployee)?.label || '-'}
            </Descriptions.Item>
            <Descriptions.Item label="每月专项合计">
              <Tag color="blue">{money(taxForm.getFieldValue('monthly_special_deduction'))}</Tag>
            </Descriptions.Item>
          </Descriptions>
          <Row gutter={12}>
            <Col span={8}>
              <Form.Item name="tax_threshold" label="起征点">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="children_education" label="子女教育">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="continuing_education" label="继续教育">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="serious_illness" label="大病医疗">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="housing_loan_interest" label="住房贷款利息">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="housing_rent" label="住房租金">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="elderly_care" label="赡养老人">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={8}>
              <Form.Item name="infant_care" label="婴幼儿照护">
                <InputNumber min={0} precision={2} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="note" label="备注"><Input /></Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default HrAttendanceCenter;
