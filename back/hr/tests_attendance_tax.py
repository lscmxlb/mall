"""HR 考勤与个税：班次判定、排班打卡、请假/加班、月度汇总、累计预扣个税与薪资联动。"""
from datetime import date, datetime, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import attendance, services, tax
from .models import (
    AttendanceMonthlySummary,
    AttendanceRecord,
    Holiday,
    LeaveRequest,
    OvertimeRequest,
    Payroll,
    PayrollLine,
    Shift,
    ShiftAssignment,
)

User = get_user_model()

DAY = date(2038, 1, 5)
DAY2 = date(2038, 1, 6)
PERIOD = '203801'


def dt(day, hour, minute=0):
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


class AttendanceTaxBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('att_admin', 'att@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('att_plain', 'att2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.emp = User.objects.create_user(
            'att_emp', 'att3@test.com', 'pwd12345', first_name='王五')
        cls.shift = Shift.objects.create(
            code='DAY', name='白班', start_time=time(9, 0), end_time=time(18, 0),
            break_minutes=60, late_grace_minutes=5, early_grace_minutes=5,
        )
        category = services.create_job_category(code='ATTCAT', name='行政')
        cls.job = services.create_job(code='ATTJOB', name='专员', category=category)
        cls.assignment = services.create_assignment(
            employee=cls.emp, job=cls.job, start_date=date(2038, 1, 1),
            salary=Decimal('21750.00'),
        )

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client

    def schedule(self, day, shift=None):
        return ShiftAssignment.objects.create(
            employee=self.emp, date=day, shift=shift if shift is not None else self.shift)


class PunchAnalysisTests(AttendanceTaxBase):
    def test_cross_midnight_shift_bounds(self):
        night = Shift.objects.create(
            code='NIGHT', name='夜班', start_time=time(22, 0), end_time=time(6, 0))
        self.assertTrue(night.is_cross_day)
        start, end = attendance.shift_bounds(DAY, night)
        self.assertEqual(start, dt(DAY, 22, 0))
        self.assertEqual(end, dt(DAY2, 6, 0))

    def test_punch_late_early_and_overtime(self):
        self.schedule(DAY)
        record = attendance.punch(
            self.emp, DAY, check_in=dt(DAY, 9, 10), check_out=dt(DAY, 18, 30))
        self.assertEqual(record.status, AttendanceRecord.Status.LATE)
        self.assertEqual(record.late_minutes, 10)
        self.assertEqual(record.early_minutes, 0)
        self.assertEqual(record.work_minutes, 500)
        self.assertEqual(record.overtime_minutes, 30)

        self.schedule(DAY2)
        early = attendance.punch(
            self.emp, DAY2, check_in=dt(DAY2, 8, 58), check_out=dt(DAY2, 17, 40))
        early.refresh_from_db()
        self.assertEqual(early.status, AttendanceRecord.Status.EARLY)
        self.assertEqual(early.early_minutes, 20)

    def test_generate_records_marks_absent_and_holiday(self):
        self.schedule(DAY)
        self.schedule(DAY2)
        Holiday.objects.create(date=DAY2, name='测试假日', kind=Holiday.Kind.HOLIDAY)
        result = attendance.generate_records(DAY, DAY2)
        self.assertEqual(result['created'], 2)
        first = AttendanceRecord.objects.get(employee=self.emp, date=DAY)
        second = AttendanceRecord.objects.get(employee=self.emp, date=DAY2)
        self.assertEqual(first.status, AttendanceRecord.Status.ABSENT)
        self.assertEqual(second.status, AttendanceRecord.Status.REST)

    def test_leave_approval_marks_attendance(self):
        self.schedule(DAY)
        attendance.generate_records(DAY, DAY)
        leave = attendance.create_leave(
            self.emp, leave_type=LeaveRequest.LeaveType.ANNUAL,
            start_at=dt(DAY, 9, 0), end_at=dt(DAY, 18, 0), days=1,
        )
        attendance.approve_leave(leave, operator=self.admin)
        record = AttendanceRecord.objects.get(employee=self.emp, date=DAY)
        self.assertEqual(record.status, AttendanceRecord.Status.LEAVE)

    def test_monthly_summary_aggregates(self):
        self.schedule(DAY)
        self.schedule(DAY2)
        attendance.punch(self.emp, DAY, check_in=dt(DAY, 9, 20), check_out=dt(DAY, 18, 0))
        leave = attendance.create_leave(
            self.emp, leave_type=LeaveRequest.LeaveType.PERSONAL,
            start_at=dt(DAY2, 9, 0), end_at=dt(DAY2, 18, 0), days=1,
        )
        attendance.approve_leave(leave, operator=self.admin)
        weekday = attendance.create_overtime(
            self.emp, day=date(2038, 1, 11), start_time=time(18, 0),
            end_time=time(21, 0), kind=OvertimeRequest.Kind.WEEKDAY,
        )
        attendance.approve_overtime(weekday, operator=self.admin)
        weekend = attendance.create_overtime(
            self.emp, day=date(2038, 1, 16), start_time=time(9, 0),
            end_time=time(11, 0), kind=OvertimeRequest.Kind.WEEKEND,
        )
        draft = attendance.create_overtime(
            self.emp, day=date(2038, 1, 17), start_time=time(9, 0),
            end_time=time(12, 0), kind=OvertimeRequest.Kind.WEEKEND,
        )
        attendance.approve_overtime(weekend, operator=self.admin)

        rows = attendance.generate_monthly_summary(PERIOD, [self.emp.pk])
        summary = rows[0]
        self.assertEqual(summary.work_days, Decimal('2.0'))
        self.assertEqual(summary.actual_days, Decimal('1.0'))
        self.assertEqual(summary.late_count, 1)
        self.assertEqual(summary.late_minutes, 20)
        self.assertEqual(summary.leave_days, Decimal('1.0'))
        self.assertEqual(summary.overtime_hours, Decimal('5.0'))
        self.assertEqual(summary.weekday_overtime_hours, Decimal('3.0'))
        self.assertEqual(summary.weekend_overtime_hours, Decimal('2.0'))
        self.assertEqual(draft.status, OvertimeRequest.Status.DRAFT)

        # 月度汇总幂等
        again = attendance.generate_monthly_summary(PERIOD, [self.emp.pk])
        self.assertEqual(AttendanceMonthlySummary.objects.filter(period=PERIOD).count(), 1)
        self.assertEqual(again[0].pk, summary.pk)


class IncomeTaxTests(AttendanceTaxBase):
    def test_tax_brackets(self):
        cases = {
            '0': '0.00',
            '36000': '1080.00',
            '144000': '11880.00',
            '300000': '43080.00',
            '960000': '250080.00',
            '1000000': '268080.00',
        }
        for taxable, expected in cases.items():
            self.assertEqual(str(tax.tax_for(Decimal(taxable))), expected)

    def test_cumulative_iit_with_special_deductions(self):
        profile = tax.profile_for(self.emp, create=True)
        profile.children_education = Decimal('1000')
        profile.housing_rent = Decimal('1000')
        profile.save()

        january = tax.compute_iit(self.emp.pk, '203801', Decimal('30000'))
        self.assertEqual(january['cumulative_taxable'], Decimal('23000.00'))
        self.assertEqual(january['tax_amount'], Decimal('690.00'))

        payroll = Payroll.objects.create(
            code='PAY-TEST-203801', period='203801', doc_date=date(2038, 1, 31),
            doc_status='CO', total_gross=Decimal('30000'), total_net=Decimal('29310'),
        )
        PayrollLine.objects.create(
            payroll=payroll, line_no=1, employee=self.emp,
            base_salary=Decimal('30000'), gross=Decimal('30000'),
            deductions=Decimal('690'), net_pay=Decimal('29310'),
            taxable_income=Decimal('30000'), tax_amount=Decimal('690'),
        )
        february = tax.compute_iit(self.emp.pk, '203802', Decimal('30000'))
        self.assertEqual(february['cumulative_taxable'], Decimal('46000.00'))
        self.assertEqual(february['cumulative_tax'], Decimal('2080.00'))
        self.assertEqual(february['tax_amount'], Decimal('1390.00'))

    def test_payroll_integrates_attendance_and_iit(self):
        self.schedule(DAY)
        self.schedule(DAY2)
        attendance.generate_records(DAY, DAY2)  # 两天均缺勤
        overtime = attendance.create_overtime(
            self.emp, day=date(2038, 1, 11), start_time=time(18, 0),
            end_time=time(20, 0), kind=OvertimeRequest.Kind.WEEKDAY,
        )
        attendance.approve_overtime(overtime, operator=self.admin)
        profile = tax.profile_for(self.emp, create=True)
        profile.elderly_care = Decimal('0')
        profile.save()

        payroll = services.generate_payroll(
            PERIOD, doc_date=date(2038, 1, 31), operator=self.admin,
            apply_attendance=True, apply_iit=True,
        )
        line = payroll.lines.get(employee=self.emp)
        # 21750 / 21.75 = 1000 元/天，125 元/小时；加班 2h×1.5=375；缺勤 2 天扣 2000
        self.assertEqual(line.gross, Decimal('22125.00'))
        self.assertEqual(line.deductions, Decimal('2513.75'))
        self.assertEqual(line.net_pay, Decimal('19611.25'))
        self.assertEqual(line.taxable_income, Decimal('22125.00'))
        self.assertEqual(line.tax_amount, Decimal('513.75'))
        codes = set(line.items.values_list('payroll_type__code', flat=True))
        self.assertTrue({'OT', 'ABSENCE', 'IIT'} <= codes)

    def test_payroll_defaults_without_new_flags(self):
        payroll = services.generate_payroll(
            PERIOD, doc_date=date(2038, 1, 31), operator=self.admin)
        self.assertEqual(payroll.total_gross, Decimal('21750.00'))
        self.assertEqual(payroll.total_deduction, Decimal('0.00'))
        self.assertEqual(payroll.lines.get(employee=self.emp).tax_amount, Decimal('0.00'))


class AttendanceTaxApiTests(AttendanceTaxBase):
    def test_permission_and_master_api(self):
        anon = APIClient()
        self.assertEqual(anon.get('/api/hr/shifts/').status_code, 401)
        plain = self.api(self.plain_token)
        self.assertEqual(plain.get('/api/hr/shifts/').status_code, 403)
        admin = self.api()

        res = admin.post('/api/hr/shifts/create/', {
            'code': 'FLEX', 'name': '弹性班', 'start_time': '10:00',
            'end_time': '19:00', 'break_minutes': 60,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['code'], 'FLEX')
        res = admin.get('/api/hr/shifts/')
        self.assertEqual(res.status_code, 200)
        self.assertGreaterEqual(res.data['count'], 2)

        res = admin.put('/api/hr/attendance-rule/', {'standard_days': '21.75'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['standard_days'], '21.75')

    def test_attendance_punch_schedule_and_summary_api(self):
        admin = self.api()
        res = admin.post('/api/hr/shift-assignments/create/', {
            'employee_id': self.emp.pk, 'date': DAY.isoformat(),
            'shift_id': self.shift.pk,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        res = admin.post('/api/hr/attendance/punch/', {
            'employee_id': self.emp.pk, 'date': DAY.isoformat(),
            'check_in': dt(DAY, 9, 15).isoformat(),
            'check_out': dt(DAY, 18, 0).isoformat(),
        }, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], 'late')
        self.assertEqual(res.data['late_minutes'], 15)
        res = admin.get(f'/api/hr/attendance/?start={DAY}&end={DAY}')
        self.assertEqual(res.data['count'], 1)
        res = admin.post('/api/hr/attendance-summary/generate/', {
            'period': PERIOD,
        }, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['count'], 1)
        res = admin.get(f'/api/hr/attendance-summary/?period={PERIOD}')
        self.assertEqual(res.data['count'], 1)

    def test_leave_overtime_and_tax_api(self):
        admin = self.api()
        res = admin.post('/api/hr/leaves/create/', {
            'employee_id': self.emp.pk, 'leave_type': 'annual',
            'start_at': dt(DAY, 9, 0).isoformat(),
            'end_at': dt(DAY, 18, 0).isoformat(), 'days': '1',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        leave_id = res.data['id']
        res = admin.post(f'/api/hr/leaves/{leave_id}/action/', {'action': 'approve'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], 'approved')

        res = admin.post('/api/hr/overtimes/create/', {
            'employee_id': self.emp.pk, 'date': DAY.isoformat(),
            'start_time': '18:00', 'end_time': '20:00', 'kind': 'weekday',
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        overtime_id = res.data['id']
        self.assertEqual(res.data['hours'], '2.0')
        res = admin.post(
            f'/api/hr/overtimes/{overtime_id}/action/', {'action': 'approve'}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['status'], 'approved')

        plain = self.api(self.plain_token)
        self.assertEqual(
            plain.put(f'/api/hr/tax-profiles/{self.emp.pk}/',
                      {'children_education': '1000'}, format='json').status_code,
            403,
        )
        res = admin.put(f'/api/hr/tax-profiles/{self.emp.pk}/', {
            'children_education': '1000', 'elderly_care': '2000',
        }, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['monthly_special_deduction'], '3000.00')
        res = admin.get('/api/hr/tax-profiles/')
        self.assertEqual(res.data['count'], 1)

    def test_payroll_generate_with_flags_api(self):
        admin = self.api()
        self.schedule(DAY)
        attendance.generate_records(DAY, DAY)
        res = admin.post('/api/hr/payrolls/generate/', {
            'period': PERIOD, 'apply_attendance': True, 'apply_iit': True,
        }, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        line = res.data['lines'][0]
        self.assertEqual(line['taxable_income'], '21750.00')
        self.assertEqual(line['deductions'], '1502.50')