"""绩效序列化（M4-9）。"""
from rest_framework import serializers

from .models import (
    Achievement,
    Benchmark,
    Goal,
    Measure,
    PerfReport,
    PerfReportLine,
    Ratio,
    SLACriteria,
    SLAGoal,
    SLAMeasure,
)


class MeasureSerializer(serializers.ModelSerializer):
    calc_type_display = serializers.CharField(
        source='get_calc_type_display', read_only=True)

    class Meta:
        model = Measure
        fields = [
            'id', 'code', 'name', 'description', 'calc_type', 'calc_type_display',
            'unit', 'is_active', 'created_at', 'updated_at',
        ]


class MeasureWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    description = serializers.CharField(required=False, allow_blank=True, max_length=300)
    calc_type = serializers.ChoiceField(choices=Measure.CalcType.choices, required=False)
    unit = serializers.CharField(required=False, allow_blank=True, max_length=20)
    is_active = serializers.BooleanField(required=False)


class GoalSerializer(serializers.ModelSerializer):
    measure_code = serializers.CharField(source='measure.code', read_only=True)
    measure_name = serializers.CharField(source='measure.name', read_only=True)
    direction_display = serializers.CharField(
        source='get_direction_display', read_only=True)

    class Meta:
        model = Goal
        fields = [
            'id', 'code', 'name', 'measure', 'measure_code', 'measure_name',
            'target_value', 'direction', 'direction_display', 'weight', 'is_active',
            'created_at', 'updated_at',
        ]


class GoalWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    measure_id = serializers.IntegerField(required=False)
    target_value = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False)
    direction = serializers.ChoiceField(choices=Goal.Direction.choices, required=False)
    weight = serializers.DecimalField(
        max_digits=6, decimal_places=2, required=False, min_value=0.01)
    is_active = serializers.BooleanField(required=False)


class RatioSerializer(serializers.ModelSerializer):
    numerator_code = serializers.CharField(source='numerator.code', read_only=True)
    denominator_code = serializers.CharField(source='denominator.code', read_only=True)

    class Meta:
        model = Ratio
        fields = [
            'id', 'code', 'name', 'numerator', 'numerator_code', 'denominator',
            'denominator_code', 'multiplier', 'is_active', 'created_at',
        ]


class RatioWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    numerator_id = serializers.IntegerField(required=False)
    denominator_id = serializers.IntegerField(required=False)
    multiplier = serializers.DecimalField(
        max_digits=10, decimal_places=4, required=False)
    is_active = serializers.BooleanField(required=False)


class BenchmarkSerializer(serializers.ModelSerializer):
    measure_code = serializers.CharField(source='measure.code', read_only=True)

    class Meta:
        model = Benchmark
        fields = [
            'id', 'code', 'name', 'measure', 'measure_code', 'target_value', 'note',
            'created_at',
        ]


class BenchmarkWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    measure_id = serializers.IntegerField(required=False)
    target_value = serializers.DecimalField(
        max_digits=18, decimal_places=4, required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class AchievementSerializer(serializers.ModelSerializer):
    measure_code = serializers.CharField(source='measure.code', read_only=True)
    measure_name = serializers.CharField(source='measure.name', read_only=True)
    unit = serializers.CharField(source='measure.unit', read_only=True)

    class Meta:
        model = Achievement
        fields = [
            'id', 'measure', 'measure_code', 'measure_name', 'unit', 'period',
            'value', 'computed_at',
        ]


class PerfReportLineSerializer(serializers.ModelSerializer):
    goal_code = serializers.CharField(source='goal.code', read_only=True)
    goal_name = serializers.CharField(source='goal.name', read_only=True)
    direction = serializers.CharField(source='goal.direction', read_only=True)

    class Meta:
        model = PerfReportLine
        fields = [
            'id', 'goal', 'goal_code', 'goal_name', 'direction', 'target_value',
            'actual_value', 'score', 'weight',
        ]


class PerfReportSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(
        source='get_status_display', read_only=True)
    lines = PerfReportLineSerializer(many=True, read_only=True)

    class Meta:
        model = PerfReport
        fields = [
            'id', 'code', 'name', 'period', 'status', 'status_display', 'total_score',
            'completed_at', 'note', 'created_at', 'updated_at', 'lines',
        ]


class PerfReportListSerializer(PerfReportSerializer):
    class Meta(PerfReportSerializer.Meta):
        fields = [f for f in PerfReportSerializer.Meta.fields if f != 'lines']


class PerfReportWriteSerializer(serializers.Serializer):
    period = serializers.CharField(max_length=6)
    name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class SLACriteriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = SLACriteria
        fields = [
            'id', 'code', 'name', 'response_hours', 'resolve_hours', 'target_percent',
            'is_active', 'created_at',
        ]


class SLACriteriaWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    response_hours = serializers.IntegerField(required=False, min_value=0)
    resolve_hours = serializers.IntegerField(required=False, min_value=1)
    target_percent = serializers.DecimalField(
        max_digits=6, decimal_places=2, required=False)
    is_active = serializers.BooleanField(required=False)


class SLAGoalSerializer(serializers.ModelSerializer):
    criteria_name = serializers.CharField(source='criteria.name', read_only=True)
    request_type_name = serializers.CharField(
        source='request_type.name', read_only=True, default='')

    class Meta:
        model = SLAGoal
        fields = [
            'id', 'code', 'name', 'criteria', 'criteria_name', 'request_type',
            'request_type_name', 'target_percent', 'is_active', 'created_at',
        ]


class SLAGoalWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=100)
    criteria_id = serializers.IntegerField(required=False)
    request_type_id = serializers.IntegerField(required=False, allow_null=True)
    target_percent = serializers.DecimalField(
        max_digits=6, decimal_places=2, required=False)
    is_active = serializers.BooleanField(required=False)


class SLAMeasureSerializer(serializers.ModelSerializer):
    goal_code = serializers.CharField(source='goal.code', read_only=True)
    goal_name = serializers.CharField(source='goal.name', read_only=True)

    class Meta:
        model = SLAMeasure
        fields = [
            'id', 'goal', 'goal_code', 'goal_name', 'period', 'total_count',
            'within_count', 'compliance_rate', 'achieved', 'computed_at',
        ]
