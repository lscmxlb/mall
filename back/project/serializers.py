"""项目域序列化（M4-2）。"""
from rest_framework import serializers

from .models import (
    ExpenseType,
    Project,
    ProjectIssue,
    ProjectIssueLine,
    ProjectLine,
    ProjectPhase,
    ProjectTask,
    TimeExpense,
    TimeExpenseLine,
)


class ProjectTaskSerializer(serializers.ModelSerializer):
    assignee_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ProjectTask
        fields = [
            'id', 'name', 'sequence', 'assignee', 'assignee_name', 'planned_hours',
            'status', 'status_display', 'note',
        ]

    def get_assignee_name(self, obj):
        return obj.assignee.username if obj.assignee else ''


class ProjectPhaseSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    tasks = ProjectTaskSerializer(many=True, read_only=True)

    class Meta:
        model = ProjectPhase
        fields = [
            'id', 'name', 'sequence', 'status', 'status_display',
            'planned_start', 'planned_end', 'note', 'tasks',
        ]


class ProjectLineSerializer(serializers.ModelSerializer):
    line_type_display = serializers.CharField(source='get_line_type_display', read_only=True)
    phase_name = serializers.CharField(source='phase.name', read_only=True, default='')
    task_name = serializers.CharField(source='task.name', read_only=True, default='')

    class Meta:
        model = ProjectLine
        fields = [
            'id', 'phase', 'phase_name', 'task', 'task_name', 'line_type',
            'line_type_display', 'name', 'quantity', 'planned_amount', 'note',
        ]


class ProjectSerializer(serializers.ModelSerializer):
    partner_name = serializers.CharField(source='partner.name', read_only=True, default='')
    manager_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    project_type_display = serializers.CharField(
        source='get_project_type_display', read_only=True)
    currency_code = serializers.CharField(source='currency.code', read_only=True, default='')
    material_cost = serializers.SerializerMethodField()
    labor_cost = serializers.SerializerMethodField()
    total_cost = serializers.SerializerMethodField()
    margin = serializers.SerializerMethodField()
    phases = ProjectPhaseSerializer(many=True, read_only=True)
    lines = ProjectLineSerializer(many=True, read_only=True)
    phase_count = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            'id', 'code', 'name', 'partner', 'partner_name', 'project_type',
            'project_type_display', 'status', 'status_display', 'manager',
            'manager_name', 'start_date', 'end_date', 'contract_amount', 'currency',
            'currency_code', 'note', 'material_cost', 'labor_cost', 'total_cost',
            'margin', 'phase_count', 'phases', 'lines', 'created_by',
            'completed_at', 'cancelled_at', 'created_at', 'updated_at',
        ]

    def get_manager_name(self, obj):
        if not obj.manager:
            return ''
        return obj.manager.get_full_name() or obj.manager.username

    def get_material_cost(self, obj):
        return str(obj.material_cost())

    def get_labor_cost(self, obj):
        return str(obj.labor_cost())

    def get_total_cost(self, obj):
        return str(obj.total_cost())

    def get_margin(self, obj):
        return str(obj.margin())

    def get_phase_count(self, obj):
        return obj.phases.count()


class ProjectListSerializer(ProjectSerializer):
    class Meta(ProjectSerializer.Meta):
        fields = [
            f for f in ProjectSerializer.Meta.fields if f not in ('phases', 'lines')
        ]


class ProjectWriteSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=150)
    partner_id = serializers.IntegerField(required=False, allow_null=True)
    project_type = serializers.ChoiceField(
        choices=Project.Type.choices, required=False)
    manager_id = serializers.IntegerField(required=False, allow_null=True)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    contract_amount = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0)
    currency_id = serializers.IntegerField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PhaseWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    sequence = serializers.IntegerField(required=False, min_value=0, default=10)
    planned_start = serializers.DateField(required=False, allow_null=True)
    planned_end = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class PhaseUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(required=False, max_length=100)
    sequence = serializers.IntegerField(required=False, min_value=0)
    status = serializers.ChoiceField(choices=ProjectPhase.Status.choices, required=False)
    planned_start = serializers.DateField(required=False, allow_null=True)
    planned_end = serializers.DateField(required=False, allow_null=True)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class TaskWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    sequence = serializers.IntegerField(required=False, min_value=0, default=10)
    assignee_id = serializers.IntegerField(required=False, allow_null=True)
    planned_hours = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=0, default=0)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class TaskUpdateSerializer(TaskWriteSerializer):
    name = serializers.CharField(required=False, max_length=100)
    status = serializers.ChoiceField(choices=ProjectTask.Status.choices, required=False)


class ProjectLineWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    line_type = serializers.ChoiceField(
        choices=ProjectLine.Type.choices, required=False, default=ProjectLine.Type.BUDGET)
    phase_id = serializers.IntegerField(required=False, allow_null=True)
    task_id = serializers.IntegerField(required=False, allow_null=True)
    quantity = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False, min_value=0, default=0)
    planned_amount = serializers.DecimalField(
        max_digits=18, decimal_places=2, required=False, min_value=0, default=0)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class ProjectIssueLineSerializer(serializers.ModelSerializer):
    sku_code = serializers.CharField(source='sku.code', read_only=True)
    product_title = serializers.CharField(source='sku.product.title', read_only=True)
    locator_code = serializers.CharField(source='locator.code', read_only=True, default='')
    lot_code = serializers.CharField(source='lot.code', read_only=True, default='')

    class Meta:
        model = ProjectIssueLine
        fields = [
            'id', 'line_no', 'sku', 'sku_code', 'product_title', 'quantity',
            'locator', 'locator_code', 'lot', 'lot_code', 'serial_no',
            'unit_cost', 'amount', 'description',
        ]


class ProjectIssueSerializer(serializers.ModelSerializer):
    project_code = serializers.CharField(source='project.code', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    phase_name = serializers.CharField(source='phase.name', read_only=True, default='')
    task_name = serializers.CharField(source='task.name', read_only=True, default='')
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    lines = ProjectIssueLineSerializer(many=True, read_only=True)

    class Meta:
        model = ProjectIssue
        fields = [
            'id', 'doc_no', 'project', 'project_code', 'project_name', 'phase',
            'phase_name', 'task', 'task_name', 'warehouse', 'warehouse_name',
            'doc_date', 'description', 'total_cost', 'doc_status',
            'doc_status_display', 'posted', 'posted_display', 'posting_note',
            'created_by_name', 'completed_at', 'created_at', 'updated_at', 'lines',
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class ProjectIssueListSerializer(ProjectIssueSerializer):
    line_count = serializers.SerializerMethodField()

    class Meta(ProjectIssueSerializer.Meta):
        fields = [
            f for f in ProjectIssueSerializer.Meta.fields if f != 'lines'
        ] + ['line_count']

    def get_line_count(self, obj):
        return obj.lines.count()


class ProjectIssueWriteSerializer(serializers.Serializer):
    project_id = serializers.IntegerField(required=False)
    warehouse_id = serializers.IntegerField(required=False)
    doc_date = serializers.DateField(required=False)
    phase_id = serializers.IntegerField(required=False, allow_null=True)
    task_id = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = serializers.ListField(child=serializers.DictField(), required=False)


class ExpenseTypeSerializer(serializers.ModelSerializer):
    unit_display = serializers.CharField(source='get_unit_display', read_only=True)

    class Meta:
        model = ExpenseType
        fields = [
            'id', 'code', 'name', 'unit', 'unit_display', 'default_rate',
            'is_billable', 'is_active', 'note', 'created_at', 'updated_at',
        ]


class ExpenseTypeWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=30)
    name = serializers.CharField(required=False, max_length=100)
    unit = serializers.ChoiceField(choices=ExpenseType.Unit.choices, required=False)
    default_rate = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, min_value=0)
    is_billable = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class TimeExpenseLineSerializer(serializers.ModelSerializer):
    expense_type_code = serializers.CharField(
        source='expense_type.code', read_only=True)
    expense_type_name = serializers.CharField(
        source='expense_type.name', read_only=True)
    expense_type_unit = serializers.CharField(
        source='expense_type.unit', read_only=True)
    task_name = serializers.CharField(source='task.name', read_only=True, default='')

    class Meta:
        model = TimeExpenseLine
        fields = [
            'id', 'line_no', 'expense_type', 'expense_type_code', 'expense_type_name',
            'expense_type_unit', 'task', 'task_name', 'work_date', 'hours', 'rate',
            'amount', 'note',
        ]


class TimeExpenseSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    project_code = serializers.CharField(source='project.code', read_only=True)
    project_name = serializers.CharField(source='project.name', read_only=True)
    phase_name = serializers.CharField(source='phase.name', read_only=True, default='')
    task_name = serializers.CharField(source='task.name', read_only=True, default='')
    payable_code = serializers.CharField(source='payable.code', read_only=True, default='')
    doc_status_display = serializers.CharField(
        source='get_doc_status_display', read_only=True)
    posted_display = serializers.CharField(source='get_posted_display', read_only=True)
    created_by_name = serializers.SerializerMethodField()
    lines = TimeExpenseLineSerializer(many=True, read_only=True)

    class Meta:
        model = TimeExpense
        fields = [
            'id', 'doc_no', 'employee', 'employee_name', 'project', 'project_code',
            'project_name', 'phase', 'phase_name', 'task', 'task_name', 'doc_date',
            'description', 'total_hours', 'total_amount', 'payable', 'payable_code',
            'doc_status', 'doc_status_display', 'posted', 'posted_display',
            'posting_note', 'created_by_name', 'completed_at', 'created_at',
            'updated_at', 'lines',
        ]

    def get_employee_name(self, obj):
        return obj.employee.get_full_name() or obj.employee.username

    def get_created_by_name(self, obj):
        return obj.created_by.username if obj.created_by else ''


class TimeExpenseListSerializer(TimeExpenseSerializer):
    line_count = serializers.SerializerMethodField()

    class Meta(TimeExpenseSerializer.Meta):
        fields = [
            f for f in TimeExpenseSerializer.Meta.fields if f != 'lines'
        ] + ['line_count']

    def get_line_count(self, obj):
        return obj.lines.count()


class TimeExpenseWriteSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField(required=False)
    project_id = serializers.IntegerField(required=False)
    phase_id = serializers.IntegerField(required=False, allow_null=True)
    task_id = serializers.IntegerField(required=False, allow_null=True)
    doc_date = serializers.DateField(required=False)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    lines = serializers.ListField(child=serializers.DictField(), required=False)
