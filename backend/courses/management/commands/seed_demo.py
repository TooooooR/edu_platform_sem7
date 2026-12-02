"""
Fill the database with demo data: users of every role, categories, courses with
modules, lessons and quizzes, enrollments with payments, learning progress,
quiz attempts, certificates and reviews.

Everything is created through the service layer, so the demo data goes through
the same GoF patterns as real usage (Factory Method, Strategy, Observer, Composite).

    python manage.py seed_demo           # only if the database has no demo data yet
    python manage.py seed_demo --reset   # delete previous demo data and create it again

All demo users have the password `demo12345`.
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from courses.models import Category, Course, FileLesson, Question, Quiz
from courses.services import CourseService
from learning.events import LearningEventPublisher
from learning.models import Certificate, Enrollment, QuizAttempt, Review
from learning.observers import CertificateObserver, ProgressObserver
from learning.services import EnrollmentService, LearningService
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

REVIEW_COMMENTS = [
    'Дуже корисний курс, все зрозуміло.',
    'Хороші матеріали, хотілося б більше практики.',
    'Викладач пояснює чітко і по суті.',
    '',
]


class Command(BaseCommand):
    help = 'Fill the database with demo data (users, courses, enrollments, progress, reports data).'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete existing demo data first')

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)  # same data on every run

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

        courses = [self._create_course(data, teachers, categories) for data in COURSES]
        published = [c for c in courses if c.status == Course.Status.PUBLISHED]
        for student in students:
            for course in random.sample(published, k=random.randint(1, 4)):
                self._enroll_and_study(student, course)

        self.stdout.write(self.style.SUCCESS(
            f'Created: 1 admin, {len(teachers)} teachers, {len(students)} students, '
            f'{len(courses)} courses, {Enrollment.objects.count()} enrollments, '
            f'{QuizAttempt.objects.count()} quiz attempts, {Certificate.objects.count()} certificates, '
            f'{Review.objects.count()} reviews.'))
        self.stdout.write(f'Login: {admin.email} / {DEMO_PASSWORD} (all demo users share this password)')

    # ------------------------------------------------------------------
    def _reset(self):
        demo_users = User.objects.filter(email__endswith=f'@{DEMO_DOMAIN}')
        for lesson in FileLesson.objects.filter(module__course__teacher__in=demo_users):
            lesson.file.delete(save=False)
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

    # ---- teacher side: CourseService + Factory Method + moderation ----
    def _create_course(self, data, teachers, categories) -> Course:
        title, cat_slug, teacher_idx, level, price, status, module_titles = data
        course = self.course_service.create_course(teachers[teacher_idx], {
            'title': title,
            'description': f'Курс «{title}» допоможе крок за кроком опанувати тему: '
                           f'від базових понять до практичних завдань. Кожен модуль завершується тестом.',
            'level': level, 'price': Decimal(price), 'category': categories[cat_slug],
        })
        for m_order, m_title in enumerate(module_titles, start=1):
            module = self.course_service.add_module(course, m_title, f'Модуль {m_order}: {m_title.lower()}.')
            self._create_lessons(module)
            self._create_quiz(module, manual=(m_order == len(module_titles)))

        if status in (Course.Status.ON_REVIEW, Course.Status.PUBLISHED):
            self.course_service.submit_for_review(course)
        if status == Course.Status.PUBLISHED:
            course.approve()
        return course

    def _create_lessons(self, module):
        add = self.course_service.add_lesson
        add(module, 'video', {'title': f'{module.title}: відеолекція',
                              'duration_min': random.randint(10, 25), 'video_url': SAMPLE_VIDEO})
        add(module, 'text', {'title': f'{module.title}: конспект', 'duration_min': random.randint(5, 15),
                             'body': f'Основні ідеї модуля «{module.title}».\n\n'
                                     'Прочитайте матеріал і перейдіть до тесту модуля.'})
        task = ContentFile(f'Практичне завдання до модуля «{module.title}».'.encode(),
                           name=f'module_{module.pk}_task.txt')
        add(module, 'file', {'title': f'{module.title}: практичне завдання',
                             'duration_min': random.randint(15, 30), 'file': task})

    def _create_quiz(self, module, manual: bool):
        questions = [
            {'text': f'Яке твердження про «{module.title}» правильне?', 'points': 1,
             'type': Question.QuestionType.SINGLE,
             'options': [{'text': 'Правильне твердження', 'is_correct': True},
                         {'text': 'Хибне твердження А'}, {'text': 'Хибне твердження Б'}]},
            {'text': 'Оберіть усі правильні варіанти.', 'points': 2, 'type': Question.QuestionType.MULTIPLE,
             'options': [{'text': 'Правильний варіант 1', 'is_correct': True},
                         {'text': 'Правильний варіант 2', 'is_correct': True},
                         {'text': 'Неправильний варіант'}]},
        ]
        if manual:
            questions.append({'text': 'Опишіть своїми словами, як ви застосуєте знання з модуля.',
                              'points': 3, 'type': Question.QuestionType.OPEN})
        self.course_service.add_quiz(
            module, f'Тест: {module.title}', questions, pass_score=60,
            grading_mode=Quiz.GradingMode.MANUAL if manual else Quiz.GradingMode.AUTO)

    # ---- student side: EnrollmentService + LearningService (Strategy, Observer, Composite) ----
    def _enroll_and_study(self, student, course):
        enrollment = self.enrollment_service.enroll(student, course)
        enrolled_at = timezone.now() - timedelta(days=random.randint(1, 120))
        # auto_now_add fields can only be back-dated with update()
        Enrollment.objects.filter(pk=enrollment.pk).update(enrolled_at=enrolled_at)
        Payment.objects.filter(student=student, course=course).update(created_at=enrolled_at)

        modules = list(course.modules.order_by('order'))
        finished_modules = random.randint(0, len(modules))
        for index, module in enumerate(modules):
            lessons = list(module.lessons.all())
            if index == finished_modules:  # the module the student is in the middle of
                for lesson in lessons[:random.randint(0, len(lessons))]:
                    self.learning_service.complete_lesson(student, lesson)
                break
            for lesson in lessons:
                self.learning_service.complete_lesson(student, lesson)
            self._take_quiz(student, module.quiz, course.teacher)

        if random.random() < 0.6:
            Review.objects.create(student=student, course=course, rating=random.choices(
                [3, 4, 5], weights=[1, 3, 4])[0], comment=random.choice(REVIEW_COMMENTS))

    def _take_quiz(self, student, quiz, teacher):
        if quiz.grading_mode == Quiz.GradingMode.AUTO and random.random() < 0.25:
            self.learning_service.submit_quiz(student, quiz, self._answers(quiz, correct=False))
        attempt = self.learning_service.submit_quiz(student, quiz, self._answers(quiz, correct=True))
        if attempt.status == QuizAttempt.Status.PENDING_REVIEW and random.random() < 0.7:
            points = {q.pk: random.randint(2, q.points)
                      for q in quiz.questions.filter(type=Question.QuestionType.OPEN)}
            self.learning_service.review_attempt(teacher, attempt, points)

    @staticmethod
    def _answers(quiz, correct: bool) -> dict:
        answers = {}
        for question in quiz.questions.prefetch_related('options'):
            if question.type == Question.QuestionType.OPEN:
                answers[question.pk] = {'text': 'Застосую знання на практиці у власному проєкті.'}
            else:
                options = [o.pk for o in question.options.all() if o.is_correct == correct]
                answers[question.pk] = {'options': options if correct else options[:1]}
        return answers
