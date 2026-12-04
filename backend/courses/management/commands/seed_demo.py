"""
Fill the database with demo data: users of every role, categories, courses with
modules, lessons and quizzes, enrollments with payments, learning progress,
quiz attempts, certificates and reviews. The content itself is in `demo_data.py`.

Everything is created through the service layer, so the demo data goes through
the same GoF patterns as real usage (Factory Method, Strategy, Observer, Composite).
Dates are spread over the last months so that reports by period have data.

    python manage.py seed_demo           # only if the database has no demo data yet
    python manage.py seed_demo --reset   # delete previous demo data and create it again

All demo users get the password from DEMO_PASSWORD in the .env file.
"""

import os
import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from courses.models import Category, Course, FileLesson, Question, Quiz
from courses.services import CourseService
from learning.events import LearningEventPublisher
from learning.models import Certificate, Enrollment, LessonProgress, QuizAttempt, Review
from learning.observers import CertificateObserver, ProgressObserver
from learning.services import EnrollmentService, LearningService
from payments.models import Payment

from .demo_data import (
    AWAITING_REVIEW, CATEGORIES, COURSES, REJECTION_REASON, REVIEWS, SOFIIA_HISTORY, STUDENTS, TEACHERS,
)

User = get_user_model()

DEMO_DOMAIN = 'edu.local'
SAMPLE_VIDEO = 'https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4'
REVIEW_RATINGS, REVIEW_WEIGHTS = [5, 4, 3, 2], [6, 4, 2, 1]


class Command(BaseCommand):
    help = 'Fill the database with demo data (users, courses, enrollments, progress, reports data).'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete existing demo data first')

    @transaction.atomic
    def handle(self, *args, **options):
        self.password = os.getenv('DEMO_PASSWORD')
        if not self.password:
            raise CommandError('Set DEMO_PASSWORD in the .env file (see README)')
        random.seed(42)  # same data on every run
        self.now = timezone.now()

        if options['reset']:
            self._reset()
        elif User.objects.filter(email__endswith=f'@{DEMO_DOMAIN}').exists():
            self.stdout.write(self.style.WARNING('Demo data already exists. Use --reset to recreate it.'))
            return

        self.course_service = CourseService()
        self.enrollment_service = EnrollmentService()
        # Observer: progress + certificates, but no emails while seeding
        publisher = LearningEventPublisher()
        publisher.subscribe(ProgressObserver())
        publisher.subscribe(CertificateObserver(publisher))
        self.learning_service = LearningService(publisher)

        admin = self._create_user('admin', 'Адмін', 'Платформи', User.Role.ADMIN,
                                  is_staff=True, is_superuser=True)
        teachers = [self._create_user(*t, User.Role.TEACHER) for t in TEACHERS]
        students = [self._create_user(*s, User.Role.STUDENT) for s in STUDENTS]
        categories = {slug: Category.objects.create(name=name, slug=slug) for name, slug in CATEGORIES}

        courses = {data[0]: self._create_course(data, teachers, categories) for data in COURSES}
        published = [c for c in courses.values() if c.status == Course.Status.PUBLISHED]

        demo_student, *others = students
        by_login = {s.email.split('@')[0]: s for s in students}
        for title, finished in SOFIIA_HISTORY:
            self._enroll_and_study(demo_student, courses[title], finished, demo=True)
        for login, title in AWAITING_REVIEW:
            self._enroll_and_study(by_login[login], courses[title], 'all', review_final=False)
        for student in others:
            free = [c for c in published if not c.enrollments.filter(student=student).exists()]
            for course in random.sample(free, k=random.randint(2, 4)):
                self._enroll_and_study(student, course)
        # every published course gets at least 2 students
        for course in published:
            enrolled = set(course.enrollments.values_list('student_id', flat=True))
            for student in random.sample([s for s in others if s.pk not in enrolled],
                                         k=max(0, 2 - len(enrolled))):
                self._enroll_and_study(student, course)

        self.stdout.write(self.style.SUCCESS(
            f'Created: 1 admin, {len(teachers)} teachers, {len(students)} students, '
            f'{len(categories)} categories, {len(courses)} courses ({len(published)} published), '
            f'{Enrollment.objects.count()} enrollments, {QuizAttempt.objects.count()} quiz attempts, '
            f'{Certificate.objects.count()} certificates, {Review.objects.count()} reviews.'))
        self.stdout.write(f'Admin: {admin.email} (all demo users have the password DEMO_PASSWORD from .env)')

    # ------------------------------------------------------------------
    def _reset(self):
        demo_users = User.objects.filter(email__endswith=f'@{DEMO_DOMAIN}')
        for lesson in FileLesson.objects.filter(module__course__teacher__in=demo_users):
            lesson.file.delete(save=False)
        Payment.objects.filter(student__in=demo_users).delete()
        QuizAttempt.objects.filter(student__in=demo_users).delete()
        Course.objects.filter(teacher__in=demo_users).delete()  # cascades modules, lessons, enrollments
        Category.objects.filter(courses__isnull=True).delete()
        demo_users.delete()
        self.stdout.write('Previous demo data deleted.')

    def _create_user(self, login, first_name, last_name, role, **extra):
        return User.objects.create_user(
            email=f'{login}@{DEMO_DOMAIN}', password=self.password,
            first_name=first_name, last_name=last_name, role=role, **extra)

    def _days_ago(self, days: float):
        return self.now - timedelta(days=days)

    # ---- teacher side: CourseService + Factory Method + moderation ----
    def _create_course(self, data, teachers, categories) -> Course:
        title, cat_slug, teacher_idx, level, price, status, description, modules = data
        course = self.course_service.create_course(teachers[teacher_idx], {
            'title': title, 'description': description, 'level': level,
            'price': Decimal(price), 'category': categories[cat_slug],
        })
        for number, (m_title, lessons, questions) in enumerate(modules, start=1):
            module = self.course_service.add_module(course, m_title, f'Модуль {number}. {lessons[0]}, '
                                                    f'{lessons[1].lower()} і практика.')
            self._create_lessons(course, module, lessons, questions)
            self._create_quiz(module, questions, manual=(number == len(modules)))

        if status != Course.Status.DRAFT:
            self.course_service.submit_for_review(course)
        if status == Course.Status.PUBLISHED:
            course.approve()
        elif status == Course.Status.REJECTED:
            course.reject(REJECTION_REASON)

        # back-date: courses were created and published several months ago
        created = self._days_ago(random.randint(170, 230))
        Course.objects.filter(pk=course.pk).update(
            created_at=created,
            published_at=created + timedelta(days=7) if status == Course.Status.PUBLISHED else None)
        course.refresh_from_db()
        return course

    def _create_lessons(self, course, module, lessons, questions):
        video, text, practice = lessons
        add = self.course_service.add_lesson
        add(module, 'video', {'title': video, 'duration_min': random.randint(12, 28),
                              'video_url': SAMPLE_VIDEO})

        theses = '\n'.join(f'• {q} — {", ".join(o[1:] for o in options if o.startswith("+"))}'
                           for q, options in questions)
        add(module, 'text', {'title': text, 'duration_min': random.randint(8, 15), 'body': (
            f'Конспект модуля «{module.title}».\n\n'
            f'У відеолекції «{video}» ми розібрали основи теми. Тут зібрано головне для повторення.\n\n'
            f'Ключові тези:\n{theses}\n\n'
            f'Далі виконайте практичне завдання «{practice}» і пройдіть тест модуля.')})

        task = (f'Практичне завдання: {practice}\n'
                f'Курс: {course.title}\nМодуль: {module.title}\n\n'
                f'Що потрібно зробити:\n'
                f'1. Повторіть матеріали уроків «{video}» і «{text}».\n'
                f'2. Виконайте завдання «{practice}» самостійно.\n'
                f'3. Збережіть результат: він знадобиться для тесту модуля.\n')
        add(module, 'file', {'title': f'Практика: {practice}', 'duration_min': random.randint(20, 40),
                             'file': ContentFile(task.encode(), name=f'module_{module.pk}_task.txt')})

    def _create_quiz(self, module, questions, manual: bool):
        items = []
        for text, options in questions:
            correct = [o for o in options if o.startswith('+')]
            items.append({
                'text': text,
                'type': Question.QuestionType.MULTIPLE if len(correct) > 1 else Question.QuestionType.SINGLE,
                'points': 2 if len(correct) > 1 else 1,
                'options': [{'text': o.lstrip('+'), 'is_correct': o.startswith('+')} for o in options],
            })
        if manual:
            items.append({'text': f'Опишіть своїми словами, як ви застосуєте знання з модуля '
                                  f'«{module.title}» на практиці.',
                          'points': 3, 'type': Question.QuestionType.OPEN})
        self.course_service.add_quiz(
            module, f'Тест: {module.title}', items, pass_score=60,
            grading_mode=Quiz.GradingMode.MANUAL if manual else Quiz.GradingMode.AUTO)

    # ---- student side: EnrollmentService + LearningService (Strategy, Observer, Composite) ----
    def _enroll_and_study(self, student, course, finished=None, demo=False, review_final=True):
        """finished: None = random progress, a number of modules or 'all'.
        demo: the demo student (every test is checked, 5-star review of a completed course).
        review_final=False: the teacher has not checked the final test yet."""
        modules = list(course.modules.order_by('order'))
        if finished is None:
            finished = random.randint(0, len(modules))
        elif finished == 'all':
            finished = len(modules)

        enrollment = self.enrollment_service.enroll(student, course)
        days_since_publish = (self.now - course.published_at).days
        enrolled_at = self._days_ago(random.randint(3, min(140, days_since_publish)))

        for index, module in enumerate(modules):
            lessons = list(module.lessons.all())
            if index == finished:  # the module the student is in the middle of
                for lesson in lessons[:random.randint(1, len(lessons))]:
                    self.learning_service.complete_lesson(student, lesson)
                break
            for lesson in lessons:
                self.learning_service.complete_lesson(student, lesson)
            is_final = index == len(modules) - 1
            self._take_quiz(student, module.quiz, course.teacher,
                            review=False if is_final and not review_final else (True if demo else None))

        self._back_date(student, course, enrollment, enrolled_at)

        if (finished == len(modules)) if demo else review_final and random.random() < 0.65:
            rating = 5 if demo else random.choices(REVIEW_RATINGS, weights=REVIEW_WEIGHTS)[0]
            comment = random.choice(REVIEWS[rating] + ([''] if rating < 5 else []))
            created = min(self.now - timedelta(hours=2), enrolled_at + timedelta(days=random.randint(5, 40)))
            review = Review.objects.create(student=student, course=course, rating=rating, comment=comment)
            Review.objects.filter(pk=review.pk).update(created_at=created)

    def _back_date(self, student, course, enrollment, enrolled_at):
        """Spread enrollment, payment, progress, attempts and certificate between enrolled_at and now."""
        studied_until = min(self.now - timedelta(hours=1), enrolled_at + timedelta(days=random.randint(2, 45)))
        # auto_now_add fields can only be back-dated with update()
        Enrollment.objects.filter(pk=enrollment.pk).update(enrolled_at=enrolled_at)
        Enrollment.objects.filter(pk=enrollment.pk, completed_at__isnull=False).update(completed_at=studied_until)
        Payment.objects.filter(student=student, course=course).update(created_at=enrolled_at)
        LessonProgress.objects.filter(enrollment=enrollment).update(completed_at=studied_until)
        attempts = QuizAttempt.objects.filter(student=student, quiz__module__course=course)
        attempts.update(submitted_at=studied_until)
        attempts.filter(reviewed_at__isnull=False).update(reviewed_at=studied_until + timedelta(hours=6))
        Certificate.objects.filter(enrollment=enrollment).update(issued_at=studied_until + timedelta(hours=6))

    def _take_quiz(self, student, quiz, teacher, review=None):
        """review: True/False = the teacher checks the manual test or not, None = by chance."""
        if quiz.grading_mode == Quiz.GradingMode.AUTO and random.random() < 0.25:
            self.learning_service.submit_quiz(student, quiz, self._answers(quiz, correct=False))
        attempt = self.learning_service.submit_quiz(student, quiz, self._answers(quiz, correct=True))
        if attempt.status == QuizAttempt.Status.PENDING_REVIEW and (review if review is not None else random.random() < 0.65):
            points = {q.pk: random.randint(2, q.points)
                      for q in quiz.questions.filter(type=Question.QuestionType.OPEN)}
            self.learning_service.review_attempt(teacher, attempt, points)

    @staticmethod
    def _answers(quiz, correct: bool) -> dict:
        answers = {}
        for question in quiz.questions.prefetch_related('options'):
            if question.type == Question.QuestionType.OPEN:
                answers[question.pk] = {'text': 'Застосую знання в навчальному проєкті: спершу повторю '
                                                'конспект, потім виконаю практичне завдання і покажу результат.'}
            else:
                options = [o.pk for o in question.options.all() if o.is_correct == correct]
                answers[question.pk] = {'options': options if correct else options[:1]}
        return answers
