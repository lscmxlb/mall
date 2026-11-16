"""培训序列化（M4-12）。"""
from rest_framework import serializers

from .models import Training, TrainingClass, TrainingEnrollment


def _user_name(user):
    if user is None:
        return ''
    return user.get_full_name() or user.username


class TrainingSerializer(serializers.ModelSerializer):
    class_count = serializers.SerializerMethodField()

    class Meta:
        model = Training
        fields = [
            'id', 'code', 'name', 'category', 'description', 'duration_hours',
            'is_active', 'class_count', 'created_at',
        ]

    def get_class_count(self, obj):
        return obj.classes.count()


class TrainingClassSerializer(serializers.ModelSerializer):
    training_name = serializers.CharField(source='training.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    enrolled_count = serializers.IntegerField(read_only=True)
    seats_left = serializers.SerializerMethodField()

    class Meta:
        model = TrainingClass
        fields = [
            'id', 'training', 'training_name', 'code', 'name', 'start_date',
            'end_date', 'location', 'instructor', 'capacity', 'status',
            'status_display', 'enrolled_count', 'seats_left', 'created_at',
        ]

    def get_seats_left(self, obj):
        return max(obj.capacity - (obj.enrolled_count or 0), 0)


class EnrollmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    class_code = serializers.CharField(source='training_class.code', read_only=True)
    class_name = serializers.CharField(source='training_class.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = TrainingEnrollment
        fields = [
            'id', 'training_class', 'class_code', 'class_name', 'employee',
            'employee_name', 'status', 'status_display', 'score', 'note',
            'enrolled_at', 'completed_at',
        ]

    def get_employee_name(self, obj):
        return _user_name(obj.employee)


class TrainingWriteSerializer(serializers.Serializer):
    code = serializers.CharField(required=False, max_length=50)
    name = serializers.CharField(required=False, max_length=200)
    category = serializers.CharField(required=False, allow_blank=True, max_length=100)
    description = serializers.CharField(required=False, allow_blank=True)
    duration_hours = serializers.DecimalField(
        max_digits=6, decimal_places=2, required=False)


class ClassWriteSerializer(serializers.Serializer):
    training_id = serializers.IntegerField()
    name = serializers.CharField(required=False, max_length=200)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    location = serializers.CharField(required=False, allow_blank=True, max_length=200)
    instructor = serializers.CharField(required=False, allow_blank=True, max_length=100)
    capacity = serializers.IntegerField(required=False, min_value=1)


class EnrollWriteSerializer(serializers.Serializer):
    employee_id = serializers.IntegerField()
    note = serializers.CharField(required=False, allow_blank=True, max_length=300)


class CompleteWriteSerializer(serializers.Serializer):
    score = serializers.DecimalField(
        max_digits=6, decimal_places=2, required=False, allow_null=True)
