"""HR 序列化（M4-7）。"""
from rest_framework import serializers

from .models import (
    Job,
    JobAssignment,
    JobCategory,
    Payroll,
    PayrollLine,
    PayrollLineItem,
    PayrollType,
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
            'payable', 'items',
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
    extra_items = serializers.ListField(child=serializers.DictField(), required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)
