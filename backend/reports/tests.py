from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from common.exceptions import DomainError
from common.testing import make_course, make_user
from learning.models import Enrollment, Review
from learning.services import EnrollmentService
from payments.models import Payment
from reports.generators import Report, ReportGenerator
from reports.services import ReportService
from users.models import User


class TemplateMethodTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.other_teacher = make_user('teacher2@test.local', User.Role.TEACHER)
        self.course = make_course(self.teacher, title='Python', price=1000, modules=1)
        self.other_course = make_course(self.other_teacher, title='Design', price=500, modules=1)
        self.students = [make_user(f's{i}@test.local') for i in range(3)]

        enroll = EnrollmentService().enroll
        for student in self.students:
            enroll(student, self.course)
        enroll(self.students[0], self.other_course)
        Review.objects.create(student=self.students[0], course=self.course, rating=5)
        Review.objects.create(student=self.students[1], course=self.course, rating=4)
        self.service = ReportService()

    def test_every_report_follows_the_same_template(self):
        for report_type in ReportService.generators:
            with self.subTest(report_type=report_type):
                report = self.service.get_report(report_type)
                self.assertIsInstance(report, Report)
                self.assertTrue(report.title)
                for row in report.rows:
                    self.assertEqual(len(row), len(report.columns))

    def test_template_method_calls_steps_in_order(self):
        calls = []

        class DummyReport(ReportGenerator):
            def get_title(self): return 'Dummy'
            def get_columns(self): return ['A']
            def collect_data(self, date_from, date_to):
                calls.append('collect')
                return [1, 2]
            def aggregate(self, data):
                calls.append('aggregate')
                return [[x] for x in data]

        report = DummyReport().generate()
        self.assertEqual(calls, ['collect', 'aggregate'])
        self.assertEqual((report.title, report.rows), ('Dummy', [[1], [2]]))

    def test_popularity(self):
        rows = self.service.get_report('popularity').rows
        self.assertEqual(rows[0][0], 'Python')
        self.assertEqual(rows[0][3:], [3, 4.5])

    def test_teacher_rating(self):
        rows = self.service.get_report('teachers').rows
        self.assertEqual(rows[0][1:], [1, 3, 2, 4.5])

    def test_revenue_with_total_and_period(self):
        rows = self.service.get_report('revenue').rows
        self.assertEqual(rows[-1], ['Разом', '', 4, Decimal('3500')])

        old = Payment.objects.filter(course=self.other_course)
        old.update(created_at=timezone.now() - timedelta(days=60))
        period_rows = self.service.get_report(
            'revenue', date_from=(timezone.now() - timedelta(days=7)).date()).rows
        self.assertEqual(period_rows[-1], ['Разом', '', 3, Decimal('3000')])

    def test_student_performance_for_one_teacher(self):
        report = self.service.get_report('performance', teacher=self.teacher)
        self.assertEqual([row[0] for row in report.rows], ['Python'])
        self.assertEqual(report.rows[0][1], Enrollment.objects.filter(course=self.course).count())

    def test_unknown_report(self):
        with self.assertRaises(DomainError):
            self.service.get_report('weather')


class ReportApiTests(TestCase):
    def setUp(self):
        from rest_framework.test import APIClient
        self.client = APIClient()
        teacher = make_user('teacher@test.local', User.Role.TEACHER)
        student = make_user('student@test.local')
        course = make_course(teacher, price=1200, modules=1)
        EnrollmentService().enroll(student, course)
        self.teacher, self.student = teacher, student
        self.admin = make_user('admin@test.local', User.Role.ADMIN)

    def test_admin_gets_reports(self):
        self.client.force_authenticate(self.admin)
        types = [r['type'] for r in self.client.get('/api/reports/').data]
        self.assertEqual(types, ['popularity', 'teachers', 'revenue', 'performance'])
        revenue = self.client.get('/api/reports/revenue/?date_from=2020-01-01').data
        self.assertEqual(revenue['rows'][-1], ['Разом', '', 1, 1200.0])
        self.assertEqual(self.client.get('/api/reports/weather/').status_code, 400)
        bad_period = self.client.get('/api/reports/revenue/?date_from=2025-02-01&date_to=2025-01-01')
        self.assertEqual(bad_period.status_code, 400)

    def test_reports_are_admin_only(self):
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get('/api/reports/revenue/').status_code, 403)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get('/api/reports/').status_code, 403)

    def test_teacher_stats(self):
        self.client.force_authenticate(self.teacher)
        stats = self.client.get('/api/teacher/stats/').data
        self.assertEqual(stats['title'], 'Успішність студентів')
        self.assertEqual(stats['rows'][0][:2], ['Test course', 1])
