"""
Fill the database with demo data: users of every role, categories, courses with
modules, lessons and quizzes, enrollments, payments and reviews.

    python manage.py seed_demo           # only if the database has no demo data yet
    python manage.py seed_demo --reset   # delete previous demo data and create it again

All demo users have the password `demo12345`.
"""

import random
import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from courses.models import (
    AnswerOption, Category, Course, FileLesson, Module, Question, Quiz, TextLesson, VideoLesson,
)
from learning.models import Enrollment, LessonProgress, QuizAttempt, Review
from payments.models import Payment

User = get_user_model()

DEMO_DOMAIN = 'edu.local'
DEMO_PASSWORD = 'demo12345'
SAMPLE_VIDEO = 'https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4'

TEACHERS = [
    ('olena.kovalenko', 'Олена', 'Коваленко'),
    ('andrii.melnyk', 'Андрій', 'Мельник'),
    ('iryna.shevchuk', 'Ірина', 'Шевчук'),
]

STUDENTS = [
    ('maksym.bondar', 'Максим', 'Бондар'),
    ('sofiia.tkachenko', 'Софія', 'Ткаченко'),
    ('dmytro.kravets', 'Дмитро', 'Кравець'),
    ('anna.lysenko', 'Анна', 'Лисенко'),
    ('taras.hnatiuk', 'Тарас', 'Гнатюк'),
    ('yulia.moroz', 'Юлія', 'Мороз'),
    ('oleh.savchuk', 'Олег', 'Савчук'),
    ('kateryna.polishchuk', 'Катерина', 'Поліщук'),
]

CATEGORIES = [
    ('Програмування', 'programming'),
    ('Маркетинг', 'marketing'),
    ('Дизайн', 'design'),
]

# (title, category slug, teacher index, level, price, status, [module titles])
COURSES = [
    ('Python для початківців', 'programming', 1, Course.Level.BEGINNER, 1200, Course.Status.PUBLISHED,
     ['Знайомство з Python', 'Умови та цикли', 'Функції']),
    ('Веб-розробка на Django', 'programming', 1, Course.Level.INTERMEDIATE, 2400, Course.Status.PUBLISHED,
     ['Архітектура Django', 'Моделі та ORM', 'REST API з DRF']),
    ('Алгоритми та структури даних', 'programming', 1, Course.Level.ADVANCED, 3000, Course.Status.PUBLISHED,
     ['Складність алгоритмів', 'Сортування', 'Графи']),
    ('Основи digital-маркетингу', 'marketing', 0, Course.Level.BEGINNER, 900, Course.Status.PUBLISHED,
     ['Що таке digital-маркетинг', 'Соцмережі', 'Аналітика']),
    ('Таргетована реклама', 'marketing', 0, Course.Level.INTERMEDIATE, 1500, Course.Status.PUBLISHED,
     ['Аудиторії', 'Рекламні кампанії']),
    ('UI/UX дизайн з нуля', 'design', 2, Course.Level.BEGINNER, 1800, Course.Status.PUBLISHED,
     ['Основи UX', 'Прототипування у Figma', 'Візуальний дизайн']),
    ('Графічний дизайн для соцмереж', 'design', 2, Course.Level.BEGINNER, 700, Course.Status.ON_REVIEW,
     ['Композиція', 'Колір і типографіка']),
    ('Просунутий TypeScript', 'programming', 1, Course.Level.ADVANCED, 2700, Course.Status.DRAFT,
     ['Система типів', 'Generics']),
]


class Command(BaseCommand):
    help = 'Fill the database with demo data (users, courses, enrollments, payments, reviews).'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete existing demo data first')

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)  # same data on every run

        if options['reset']:
            self._reset()
        elif User.objects.filter(email__endswith=f'@{DEMO_DOMAIN}').exists():
            self.stdout.write(self.style.WARNING(
                'Demo data already exists. Use --reset to recreate it.'))
            return

        admin = self._create_user('admin', 'Адмін', 'Платформи', User.Role.ADMIN,
                                  is_staff=True, is_superuser=True)
        teachers = [self._create_user(*t, User.Role.TEACHER) for t in TEACHERS]
        students = [self._create_user(*s, User.Role.STUDENT) for s in STUDENTS]
        categories = {slug: Category.objects.create(name=name, slug=slug) for name, slug in CATEGORIES}

        courses = [self._create_course(data, teachers, categories) for data in COURSES]
        published = [c for c in courses if c.status == Course.Status.PUBLISHED]
        self._create_enrollments(students, published)

        self.stdout.write(self.style.SUCCESS(
            f'Created: 1 admin, {len(teachers)} teachers, {len(students)} students, '
            f'{len(courses)} courses, {Enrollment.objects.count()} enrollments, '
            f'{Payment.objects.count()} payments, {Review.objects.count()} reviews.'))
        self.stdout.write(f'Login: {admin.email} / {DEMO_PASSWORD} (all demo users share this password)')

    # ------------------------------------------------------------------
    def _reset(self):
        demo_users = User.objects.filter(email__endswith=f'@{DEMO_DOMAIN}')
        Payment.objects.filter(student__in=demo_users).delete()
        QuizAttempt.objects.filter(student__in=demo_users).delete()
        Course.objects.filter(teacher__in=demo_users).delete()  # cascades modules, lessons, enrollments
        Category.objects.filter(slug__in=[slug for _, slug in CATEGORIES], courses__isnull=True).delete()
        demo_users.delete()
        self.stdout.write('Previous demo data deleted.')

    def _create_user(self, login, first_name, last_name, role, **extra):
        return User.objects.create_user(
            email=f'{login}@{DEMO_DOMAIN}', password=DEMO_PASSWORD,
            first_name=first_name, last_name=last_name, role=role, **extra)

    def _create_course(self, data, teachers, categories):
        title, cat_slug, teacher_idx, level, price, status, module_titles = data
        course = Course.objects.create(
            title=title,
            description=f'Курс «{title}» допоможе крок за кроком опанувати тему: '
                        f'від базових понять до практичних завдань. Кожен модуль завершується тестом.',
            level=level, price=Decimal(price), status=status,
            teacher=teachers[teacher_idx], category=categories[cat_slug],
            published_at=timezone.now() if status == Course.Status.PUBLISHED else None,
        )
        for m_order, m_title in enumerate(module_titles, start=1):
            module = Module.objects.create(course=course, title=m_title, order=m_order,
                                           description=f'Модуль {m_order}: {m_title.lower()}.')
            self._create_lessons(module)
            self._create_quiz(module, manual=(m_order == len(module_titles)))
        return course

    def _create_lessons(self, module):
        VideoLesson.objects.create(module=module, order=1, title=f'{module.title}: відеолекція',
                                   duration_min=random.randint(10, 25), video_url=SAMPLE_VIDEO)
        TextLesson.objects.create(module=module, order=2, title=f'{module.title}: конспект',
                                  duration_min=random.randint(5, 15),
                                  body=f'Основні ідеї модуля «{module.title}».\n\n'
                                       'Прочитайте матеріал і перейдіть до тесту модуля.')
        file_lesson = FileLesson(module=module, order=3, title=f'{module.title}: практичне завдання',
                                 duration_min=random.randint(15, 30))
        file_lesson.file.save(f'module_{module.pk}_task.txt',
                              ContentFile(f'Практичне завдання до модуля «{module.title}».'.encode()),
                              save=True)

    def _create_quiz(self, module, manual: bool):
        quiz = Quiz.objects.create(
            module=module, title=f'Тест: {module.title}', pass_score=60,
            grading_mode=Quiz.GradingMode.MANUAL if manual else Quiz.GradingMode.AUTO)

        q1 = Question.objects.create(quiz=quiz, order=1, points=1, type=Question.QuestionType.SINGLE,
                                     text=f'Яке твердження про «{module.title}» правильне?')
        AnswerOption.objects.create(question=q1, text='Правильне твердження', is_correct=True)
        AnswerOption.objects.create(question=q1, text='Хибне твердження А')
        AnswerOption.objects.create(question=q1, text='Хибне твердження Б')

        q2 = Question.objects.create(quiz=quiz, order=2, points=2, type=Question.QuestionType.MULTIPLE,
                                     text='Оберіть усі правильні варіанти.')
        AnswerOption.objects.create(question=q2, text='Правильний варіант 1', is_correct=True)
        AnswerOption.objects.create(question=q2, text='Правильний варіант 2', is_correct=True)
        AnswerOption.objects.create(question=q2, text='Неправильний варіант')

        if manual:
            Question.objects.create(quiz=quiz, order=3, points=3, type=Question.QuestionType.OPEN,
                                    text='Опишіть своїми словами, як ви застосуєте знання з модуля.')

    def _create_enrollments(self, students, courses):
        now = timezone.now()
        for student in students:
            for course in random.sample(courses, k=random.randint(1, 4)):
                enrolled_at = now - timedelta(days=random.randint(1, 120))
                enrollment = Enrollment.objects.create(student=student, course=course)
                payment = Payment.objects.create(student=student, course=course, amount=course.price,
                                                 transaction_id=f'DEMO-{uuid.uuid4().hex[:12].upper()}')
                # auto_now_add fields can only be back-dated with update()
                Enrollment.objects.filter(pk=enrollment.pk).update(enrolled_at=enrolled_at)
                Payment.objects.filter(pk=payment.pk).update(created_at=enrolled_at)

                lessons = [lesson for module in course.modules.all() for lesson in module.lessons.all()]
                for lesson in lessons[:random.randint(0, len(lessons))]:
                    LessonProgress.objects.create(enrollment=enrollment, lesson=lesson)

                if random.random() < 0.6:
                    Review.objects.create(student=student, course=course, rating=random.randint(3, 5),
                                          comment=random.choice([
                                              'Дуже корисний курс, все зрозуміло.',
                                              'Хороші матеріали, хотілося б більше практики.',
                                              'Викладач пояснює чітко і по суті.',
                                              '',
                                          ]))
