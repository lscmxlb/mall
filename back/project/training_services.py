"""培训服务（M4-12）：课程/班次/报名/结业。"""
from django.db import transaction
from django.utils import timezone

from core.services import next_number

from .models import Training, TrainingClass, TrainingEnrollment


def create_training(*, code, name, category='', description='', duration_hours=0):
    code = (code or '').strip().upper()
    if not code or not (name or '').strip():
        raise ValueError('课程编码与名称不能为空')
    return Training.objects.update_or_create(
        code=code,
        defaults={
            'name': name.strip()[:200], 'category': (category or '')[:100],
            'description': description or '', 'duration_hours': duration_hours or 0,
            'is_active': True,
        },
    )[0]


def update_training(training, **fields):
    for key in ('name', 'category', 'description', 'duration_hours', 'is_active'):
        if key in fields:
            setattr(training, key, fields[key])
    training.save()
    return training


def delete_training(training):
    if training.classes.exists():
        raise ValueError('课程下存在班次，不能删除')
    training.delete()


def create_class(training, *, name, start_date=None, end_date=None, location='',
                 instructor='', capacity=30):
    if not (name or '').strip():
        raise ValueError('班次名称不能为空')
    if start_date and end_date and end_date < start_date:
        raise ValueError('结束日期不能早于开始日期')
    return TrainingClass.objects.create(
        training=training, code=next_number('training_class'), name=name.strip()[:200],
        start_date=start_date, end_date=end_date, location=(location or '')[:200],
        instructor=(instructor or '')[:100], capacity=max(int(capacity or 0), 1),
    )


def open_class(training_class):
    if training_class.status in (TrainingClass.Status.CLOSED,
                                 TrainingClass.Status.CANCELLED):
        raise ValueError('已结束/已取消班次不能开放报名')
    training_class.status = TrainingClass.Status.OPEN
    training_class.save(update_fields=['status'])
    return training_class


@transaction.atomic
def enroll(training_class, employee, note=''):
    training_class = TrainingClass.objects.select_for_update().get(pk=training_class.pk)
    if training_class.status not in (TrainingClass.Status.PLANNED,
                                     TrainingClass.Status.OPEN):
        raise ValueError('班次未开放报名')
    if training_class.status == TrainingClass.Status.PLANNED:
        open_class(training_class)
    existing = TrainingEnrollment.objects.filter(
        training_class=training_class, employee=employee).first()
    if existing is not None:
        if existing.status == TrainingEnrollment.Status.CANCELLED:
            existing.status = TrainingEnrollment.Status.ENROLLED
            existing.note = (note or '')[:300]
            existing.save(update_fields=['status', 'note'])
            return existing
        raise ValueError('该员工已报名此班次')
    active = training_class.enrollments.exclude(
        status=TrainingEnrollment.Status.CANCELLED).count()
    if active >= training_class.capacity:
        raise ValueError('班次名额已满')
    return TrainingEnrollment.objects.create(
        training_class=training_class, employee=employee, note=(note or '')[:300])


def cancel_enrollment(enrollment):
    if enrollment.status == TrainingEnrollment.Status.CANCELLED:
        return enrollment
    enrollment.status = TrainingEnrollment.Status.CANCELLED
    enrollment.save(update_fields=['status'])
    return enrollment


def complete_enrollment(enrollment, *, score=None):
    if enrollment.status == TrainingEnrollment.Status.CANCELLED:
        raise ValueError('已取消报名不能结业')
    enrollment.status = TrainingEnrollment.Status.COMPLETED
    enrollment.score = score
    enrollment.completed_at = timezone.now()
    enrollment.save(update_fields=['status', 'score', 'completed_at'])
    return enrollment


def close_class(training_class):
    training_class.status = TrainingClass.Status.CLOSED
    training_class.save(update_fields=['status'])
    return training_class


def cancel_class(training_class):
    training_class.status = TrainingClass.Status.CANCELLED
    training_class.save(update_fields=['status'])
    return training_class


def training_stats():
    return {
        'trainings': Training.objects.filter(is_active=True).count(),
        'classes': TrainingClass.objects.count(),
        'open_classes': TrainingClass.objects.filter(
            status=TrainingClass.Status.OPEN).count(),
        'enrollments': TrainingEnrollment.objects.exclude(
            status=TrainingEnrollment.Status.CANCELLED).count(),
        'completed': TrainingEnrollment.objects.filter(
            status=TrainingEnrollment.Status.COMPLETED).count(),
    }
