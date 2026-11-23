"""HR 序列化（M4-7 + 考勤/个税扩展）。"""
from rest_framework import serializers

from .models import (
    AttendanceMonthlySummary,
    AttendanceRecord,
    AttendanceRule,
    EmployeeTaxProfile,
    Holiday,
    Job,
    JobAssignment,
    JobCategory,
    LeaveRequest,
    OvertimeRequest,
    Payroll,
    PayrollLine,
    PayrollLineItem,
    PayrollType,
    Shift,
    ShiftAssignment,
)


def _employee_name(user):
    if user is None:
        return ''
    return user.get_full_name() or user.username


class EmployeeSerializer(serializers.Serializer):
    """员工下拉（复用 users.User，不另建员工主数据）。"""

    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(read_only=True)
    name = serializers.SerializerMethodField()

    def get_name(self, obj):
        return _employee_name(obj)


class JobCategorySerializer(serializers.ModelSerializer):
    job_count = serializers.SerializerMethodField()

    class Meta:
        model = JobCategory
        fields = [
            'id', 'code', 'name', 'description', 'is_active', 'job_count',
            'created_at', 'updated_at',
        ]

    def get_job_count(self, obj):
        return obj.jobs.count()


class JobCategoryWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    is_active = serializers.BooleanField(required=False)


class JobSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    assignment_count = serializers.SerializerMethodField()

    class Meta:
        model = Job
        fields = [
            'id', 'code', 'name', 'category', 'category_name', 'description',
            'is_active', 'assignment_count', 'created_at', 'updated_at',
        ]

    def get_assignment_count(self, obj):
        return obj.assignments.count()


class JobWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    is_active = serializers.BooleanField(required=False)


class JobAssignmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    job_code = serializers.CharField(source='job.code', read_only=True)
    job_name = serializers.CharField(source='job.name', read_only=True)

    class Meta:
        model = JobAssignment
        fields = [
            'id', 'employee', 'employee_name', 'job', 'job_code', 'job_name',
            'start_date', 'end_date', 'is_primary', 'salary', 'note',
            'created_at', 'updated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)


class JobAssignmentWriteSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(required=False)
    job_id = serializers.IntegerField(required=False)
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False, allow_null=True)
    is_primary = serializers.BooleanField(required=False, default=True)
    salary = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, min_value=0)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PayrollTypeSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = PayrollType
        fields = [
            'id', 'code', 'name', 'type', 'type_display', 'default_amount',
            'taxable', 'sort_order', 'is_active', 'created_at', 'updated_at',
        ]


class PayrollTypeWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    type = serializers.ChoiceField(choices=PayrollType.Type.choices, required=False)
    default_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, min_value=0)
    taxable = serializers.BooleanField(required=False, default=True)
    sort_order = serializers.IntegerField(required=False, min_value=0)
    is_active = serializers.BooleanField(required=False)


class PayrollLineItemSerializer(serializers.ModelSerializer):
    payroll_type_code = serializers.CharField(
        source='payroll_type.code', read_only=True)
    payroll_type_name = serializers.CharField(
        source='payroll_type.name', read_only=True)
    item_type = serializers.CharField(source='payroll_type.type', read_only=True)

    class Meta:
        model = PayrollLineItem
        fields = [
            'id', 'payroll_type', 'payroll_type_code', 'payroll_type_name',
            'item_type', 'amount', 'note',
        ]


class PayrollLineSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    job_code = serializers.CharField(source='job.code', read_only=True, default='')
    job_name = serializers.CharField(source='job.name', read_only=True, default='')
    items = PayrollLineItemSerializer(many=True, read_only=True)

    class Meta:
        model = PayrollLine
        fields = [
            'id', 'line_no', 'employee', 'employee_name', 'job', 'job_code',
            'job_name', 'base_salary', 'gross', 'deductions', 'net_pay',
            'taxable_income', 'tax_amount', 'cumulative_taxable', 'cumulative_tax',
            'special_deduction', 'payable', 'items',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)


class PayrollSerializer(serializers.ModelSerializer):
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True)
    lines = PayrollLineSerializer(many=True, read_only=True)

    class Meta:
        model = Payroll
        fields = [
            'id', 'code', 'period', 'doc_date', 'total_gross', 'total_deduction',
            'total_net', 'line_count', 'completed_at', 'doc_status',
            'doc_status_display', 'posted', 'posting_note', 'note',
            'created_at', 'updated_at', 'lines',
        ]


class PayrollListSerializer(PayrollSerializer):
    class Meta(PayrollSerializer.Meta):
        fields = [f for f in PayrollSerializer.Meta.fields if f != 'lines']


class PayrollGenerateSerializer(serializers.Serializer):
    period = serializers.CharField(max_length=6)
    doc_date = serializers.DateField(required=False)
    include_defaults = serializers.BooleanField(required=False, default=True)
    apply_attendance = serializers.BooleanField(required=False, default=False)
    apply_iit = serializers.BooleanField(required=False, default=False)
    extra_items = serializers.ListField(child=serializers.DictField(), required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


# ---------------------------------------------------------------------------
# 考勤 / 个税
# ---------------------------------------------------------------------------


class ShiftSerializer(serializers.ModelSerializer):
    is_cross_day = serializers.BooleanField(read_only=True)

    class Meta:
        model = Shift
        fields = [
            'id', 'code', 'name', 'start_time', 'end_time', 'break_minutes',
            'late_grace_minutes', 'early_grace_minutes', 'is_cross_day',
            'is_active', 'note', 'created_at', 'updated_at',
        ]


class ShiftWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    break_minutes = serializers.IntegerField(required=False, min_value=0, max_value=1440)
    late_grace_minutes = serializers.IntegerField(required=False, min_value=0, max_value=600)
    early_grace_minutes = serializers.IntegerField(required=False, min_value=0, max_value=600)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class AttendanceRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttendanceRule
        fields = [
            'id', 'code', 'name', 'standard_days', 'daily_hours',
            'weekday_multiplier', 'weekend_multiplier', 'holiday_multiplier',
            'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class HolidaySerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source='get_kind_display', read_only=True)

    class Meta:
        model = Holiday
        fields = ['id', 'date', 'name', 'kind', 'kind_display', 'created_at']


class ShiftAssignmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    shift_code = serializers.CharField(source='shift.code', read_only=True, default='')
    shift_name = serializers.CharField(source='shift.name', read_only=True, default='')

    class Meta:
        model = ShiftAssignment
        fields = [
            'id', 'employee', 'employee_name', 'date', 'shift', 'shift_code',
            'shift_name', 'note', 'created_at', 'updated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)


class ShiftAssignmentWriteSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(required=False)
    date = serializers.DateField(required=False)
    shift_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    shift_code = serializers.CharField(source='shift.code', read_only=True, default='')
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    source_display = serializers.CharField(source='get_source_display', read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            'id', 'employee', 'employee_name', 'date', 'shift', 'shift_code',
            'check_in', 'check_out', 'status', 'status_display', 'late_minutes',
            'early_minutes', 'work_minutes', 'overtime_minutes', 'source',
            'source_display', 'note', 'created_at', 'updated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)


class AttendancePunchSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(required=False)
    date = serializers.DateField(required=False)
    check_in = serializers.DateTimeField(required=False, allow_null=True)
    check_out = serializers.DateTimeField(required=False, allow_null=True)
    shift_id = serializers.IntegerField(required=False, allow_null=True)
    source = serializers.ChoiceField(
        choices=AttendanceRecord.Source.choices, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class LeaveRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    leave_type_display = serializers.CharField(
        source='get_leave_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = [
            'id', 'employee', 'employee_name', 'leave_type', 'leave_type_display',
            'start_at', 'end_at', 'days', 'reason', 'status', 'status_display',
            'approved_by', 'approved_by_name', 'approved_at', 'created_at', 'updated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)

    def get_approved_by_name(self, obj):
        return _employee_name(obj.approved_by)


class LeaveWriteSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(required=False)
    leave_type = serializers.ChoiceField(choices=LeaveRequest.LeaveType.choices, required=False)
    start_at = serializers.DateTimeField(required=False)
    end_at = serializers.DateTimeField(required=False)
    days = serializers.DecimalField(
        max_digits=5, decimal_places=1, required=False, min_value=0)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


class OvertimeRequestSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    kind_display = serializers.CharField(source='get_kind_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    approved_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OvertimeRequest
        fields = [
            'id', 'employee', 'employee_name', 'date', 'start_time', 'end_time',
            'hours', 'kind', 'kind_display', 'reason', 'status', 'status_display',
            'approved_by', 'approved_by_name', 'approved_at', 'created_at', 'updated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)

    def get_approved_by_name(self, obj):
        return _employee_name(obj.approved_by)


class OvertimeWriteSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(required=False)
    date = serializers.DateField(required=False)
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    hours = serializers.DecimalField(
        max_digits=4, decimal_places=1, required=False, min_value=0)
    kind = serializers.ChoiceField(choices=OvertimeRequest.Kind.choices, required=False)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=300)


class AttendanceSummarySerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceMonthlySummary
        fields = [
            'id', 'employee', 'employee_name', 'period', 'work_days', 'actual_days',
            'late_count', 'late_minutes', 'early_count', 'early_minutes',
            'absent_days', 'leave_days', 'missing_count', 'overtime_hours',
            'weekday_overtime_hours', 'weekend_overtime_hours',
            'holiday_overtime_hours', 'generated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)


class EmployeeTaxProfileSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    monthly_special_deduction = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = EmployeeTaxProfile
        fields = [
            'id', 'employee', 'employee_name', 'tax_threshold', 'children_education',
            'continuing_education', 'serious_illness', 'housing_loan_interest',
            'housing_rent', 'elderly_care', 'infant_care',
            'monthly_special_deduction', 'note', 'created_at', 'updated_at',
        ]

    def get_employee_name(self, obj):
        return _employee_name(obj.employee)


class EmployeeTaxProfileWriteSerializer(serializers.Serializer):
    tax_threshold = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    children_education = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    continuing_education = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    serious_illness = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    housing_loan_interest = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    housing_rent = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    elderly_care = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    infant_care = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
