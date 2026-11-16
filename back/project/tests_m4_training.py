"""M4-12 培训：课程/班次/报名容量/结业/API。"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from . import training_services as services
from .models import Training, TrainingClass, TrainingEnrollment

User = get_user_model()


class TrainingBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser('tr_admin', 't@test.com', 'pwd12345')
        cls.admin_token = Token.objects.create(user=cls.admin)
        cls.plain = User.objects.create_user('tr_user', 't2@test.com', 'pwd12345')
        cls.plain_token = Token.objects.create(user=cls.plain)
        cls.employee = User.objects.create_user('tr_emp', 't3@test.com', 'pwd12345')
        cls.training = services.create_training(
            code='SAFE', name='安全生产', duration_hours=8)

    def api(self, token=None):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f'Token {(token or self.admin_token).key}')
        return client


class TrainingServiceTests(TrainingBase):
    def test_class_and_enrollment(self):
        training_class = services.create_class(
            self.training, name='10 月班', capacity=1)
        enrollment = services.enroll(training_class, self.employee)
        training_class.refresh_from_db()
        self.assertEqual(training_class.status, TrainingClass.Status.OPEN)
        self.assertEqual(training_class.enrolled_count, 1)
        with self.assertRaises(ValueError):
            services.enroll(training_class, self.employee)
        other = User.objects.create_user('tr_emp2', 't4@test.com', 'pwd12345')
        with self.assertRaises(ValueError):
            services.enroll(training_class, other)
        services.complete_enrollment(enrollment, score=Decimal('88'))
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, TrainingEnrollment.Status.COMPLETED)
        self.assertEqual(enrollment.score, Decimal('88'))

    def test_cancel_then_reenroll(self):
        training_class = services.create_class(self.training, name='11 月班')
        enrollment = services.enroll(training_class, self.employee)
        services.cancel_enrollment(enrollment)
        self.assertEqual(training_class.enrolled_count, 0)
        again = services.enroll(training_class, self.employee)
        self.assertEqual(again.pk, enrollment.pk)
        self.assertEqual(again.status, TrainingEnrollment.Status.ENROLLED)

    def test_date_validation_and_guards(self):
        with self.assertRaises(ValueError):
            services.create_class(
                self.training, name='倒序', start_date='2026-11-20', end_date='2026-11-19')
        services.create_class(self.training, name='班次')
        with self.assertRaises(ValueError):
            services.delete_training(self.training)

    def test_stats(self):
        training_class = services.create_class(self.training, name='统计班')
        services.enroll(training_class, self.employee)
        stats = services.training_stats()
        self.assertEqual(stats['trainings'], 1)
        self.assertEqual(stats['classes'], 1)
        self.assertEqual(stats['enrollments'], 1)


class TrainingApiTests(TrainingBase):
    def test_permission_and_flow(self):
        denied = self.api(self.plain_token).get('/api/project/training/courses/')
        self.assertEqual(denied.status_code, 403)

        client = self.api()
        course = client.post('/api/project/training/courses/create/',
                             {'code': 'QC', 'name': '质量管理'}, format='json')
        self.assertEqual(course.status_code, 201, course.data)

        training_class = client.post('/api/project/training/classes/create/', {
            'training_id': course.data['id'], 'name': '一期班',
            'capacity': 2, 'start_date': '2026-12-01', 'end_date': '2026-12-02',
        }, format='json')
        self.assertEqual(training_class.status_code, 201, training_class.data)

        opened = client.post(
            f"/api/project/training/classes/{training_class.data['id']}/open/")
        self.assertEqual(opened.status_code, 200, opened.data)

        enrollment = client.post('/api/project/training/enrollments/create/', {
            'class_id': training_class.data['id'], 'employee_id': self.employee.id,
        }, format='json')
        self.assertEqual(enrollment.status_code, 201, enrollment.data)

        completed = client.post(
            f"/api/project/training/enrollments/{enrollment.data['id']}/complete/",
            {'score': '90'}, format='json')
        self.assertEqual(completed.status_code, 200, completed.data)
        self.assertEqual(completed.data['status'], 'completed')

        stats = client.get('/api/project/training/stats/')
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.data['completed'], 1)
