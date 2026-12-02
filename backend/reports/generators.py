"""
GoF Template Method — reports.

`ReportGenerator.generate()` is the template method: it fixes the order of the
steps  collect data -> aggregate -> build the report. Subclasses implement only
the varying steps (`get_title`, `get_columns`, `collect_data`, `aggregate`),
so every report has the same structure and the same output format (Report).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from django.db.models import Avg, Count, Q, QuerySet, Sum
from django.utils import timezone

from courses.models import Course
from learning.models import Enrollment, QuizAttempt
from payments.models import Payment
from users.models import User


@dataclass
class Report:
    title: str
    columns: list[str]
    rows: list[list]
    date_from: date | None = None
    date_to: date | None = None
    generated_at: datetime = field(default_factory=timezone.now)


class ReportGenerator(ABC):
    """AbstractClass."""

    def generate(self, date_from: date | None = None, date_to: date | None = None) -> Report:
        """Template method — the skeleton is the same for every report."""
        data = self.collect_data(date_from, date_to)
        rows = self.aggregate(data)
        return self.build_report(rows, date_from, date_to)

    # ---- steps implemented by subclasses ----
    @abstractmethod
    def get_title(self) -> str: ...

    @abstractmethod
    def get_columns(self) -> list[str]: ...

    @abstractmethod
    def collect_data(self, date_from: date | None, date_to: date | None) -> QuerySet: ...

    @abstractmethod
    def aggregate(self, data: QuerySet) -> list[list]: ...

    # ---- common step ----
    def build_report(self, rows: list[list], date_from, date_to) -> Report:
        return Report(title=self.get_title(), columns=self.get_columns(), rows=rows,
                      date_from=date_from, date_to=date_to)

    # ---- helper for subclasses ----
    @staticmethod
    def period_filter(field_name: str, date_from, date_to) -> Q:
        condition = Q()
        if date_from:
            condition &= Q(**{f'{field_name}__date__gte': date_from})
        if date_to:
            condition &= Q(**{f'{field_name}__date__lte': date_to})
        return condition


def _rating(value) -> float | None:
    return round(value, 2) if value is not None else None


class CoursePopularityReport(ReportGenerator):
    def get_title(self):
        return 'Популярність курсів'

    def get_columns(self):
        return ['Курс', 'Категорія', 'Викладач', 'Записів за період', 'Середня оцінка']

    def collect_data(self, date_from, date_to):
        period = self.period_filter('enrollments__enrolled_at', date_from, date_to)
        return (Course.objects.filter(status=Course.Status.PUBLISHED)
                .select_related('category', 'teacher')
                .annotate(enrollment_count=Count('enrollments', filter=period, distinct=True),
                          avg_rating=Avg('reviews__rating')))

    def aggregate(self, data):
        courses = sorted(data, key=lambda c: (c.enrollment_count, c.avg_rating or 0), reverse=True)
        return [[c.title, c.category.name, str(c.teacher), c.enrollment_count, _rating(c.avg_rating)]
                for c in courses]


class TeacherRatingReport(ReportGenerator):
    def get_title(self):
        return 'Рейтинг викладачів'

    def get_columns(self):
        return ['Викладач', 'Курсів', 'Студентів за період', 'Відгуків', 'Середня оцінка']

    def collect_data(self, date_from, date_to):
        period = self.period_filter('taught_courses__enrollments__enrolled_at', date_from, date_to)
        return (User.objects.filter(role=User.Role.TEACHER)
                .annotate(course_count=Count('taught_courses', distinct=True),
                          student_count=Count('taught_courses__enrollments', filter=period, distinct=True),
                          review_count=Count('taught_courses__reviews', distinct=True)))

    def aggregate(self, data):
        rows = []
        for teacher in data:
            # average over the teacher's reviews, computed separately to avoid join duplicates
            avg = Course.objects.filter(teacher=teacher).aggregate(v=Avg('reviews__rating'))['v']
            rows.append([str(teacher), teacher.course_count, teacher.student_count,
                         teacher.review_count, _rating(avg)])
        return sorted(rows, key=lambda r: (r[4] or 0, r[2]), reverse=True)


class RevenueReport(ReportGenerator):
    def get_title(self):
        return 'Фінансові показники'

    def get_columns(self):
        return ['Курс', 'Викладач', 'Оплат', 'Дохід, грн']

    def collect_data(self, date_from, date_to):
        return (Payment.objects.filter(status=Payment.Status.SUCCESS)
                .filter(self.period_filter('created_at', date_from, date_to))
                .values('course__title', 'course__teacher__first_name', 'course__teacher__last_name')
                .annotate(payment_count=Count('id'), revenue=Sum('amount')))

    def aggregate(self, data):
        rows = sorted(
            ([p['course__title'],
              f"{p['course__teacher__first_name']} {p['course__teacher__last_name']}",
              p['payment_count'], p['revenue']] for p in data),
            key=lambda r: r[3], reverse=True)
        total_payments = sum(r[2] for r in rows)
        total_revenue = sum((r[3] for r in rows), Decimal('0'))
        rows.append(['Разом', '', total_payments, total_revenue])
        return rows


class StudentPerformanceReport(ReportGenerator):
    """Teacher statistics: success of students on the teacher's courses."""

    def __init__(self, teacher: User | None = None):
        self.teacher = teacher

    def get_title(self):
        return 'Успішність студентів'

    def get_columns(self):
        return ['Курс', 'Студентів', 'Завершили', 'Середній прогрес, %',
                'Середній бал тестів, %', 'Очікують перевірки']

    def collect_data(self, date_from, date_to):
        courses = Course.objects.all()
        if self.teacher is not None:
            courses = courses.filter(teacher=self.teacher)
        return courses.filter(
            pk__in=Enrollment.objects.filter(self.period_filter('enrolled_at', date_from, date_to))
            .values('course_id'))

    def aggregate(self, data):
        rows = []
        for course in data:
            enrollments = course.enrollments.aggregate(
                total=Count('id'),
                completed=Count('id', filter=Q(status=Enrollment.Status.COMPLETED)),
                avg_progress=Avg('progress'))
            attempts = QuizAttempt.objects.filter(quiz__module__course=course)
            graded = [a.percent for a in attempts.exclude(status=QuizAttempt.Status.PENDING_REVIEW)]
            pending = attempts.filter(status=QuizAttempt.Status.PENDING_REVIEW).count()
            rows.append([
                course.title, enrollments['total'], enrollments['completed'],
                round(enrollments['avg_progress'] or 0, 1),
                round(sum(graded) / len(graded), 1) if graded else None,
                pending,
            ])
        return sorted(rows, key=lambda r: r[1], reverse=True)
