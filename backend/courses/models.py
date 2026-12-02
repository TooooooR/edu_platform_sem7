from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField('назва', max_length=100, unique=True)
    slug = models.SlugField('slug', max_length=100, unique=True)

    class Meta:
        verbose_name = 'категорія'
        verbose_name_plural = 'категорії'
        ordering = ['name']

    def __str__(self):
        return self.name


class Course(models.Model):
    class Level(models.TextChoices):
        BEGINNER = 'beginner', 'Початковий'
        INTERMEDIATE = 'intermediate', 'Середній'
        ADVANCED = 'advanced', 'Просунутий'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Чернетка'
        ON_REVIEW = 'on_review', 'На модерації'
        PUBLISHED = 'published', 'Опублікований'
        REJECTED = 'rejected', 'Відхилений'
        ARCHIVED = 'archived', 'В архіві'

    title = models.CharField('назва', max_length=200)
    description = models.TextField('опис')
    level = models.CharField('рівень', max_length=16, choices=Level.choices, default=Level.BEGINNER)
    price = models.DecimalField('ціна, грн', max_digits=8, decimal_places=2, default=0,
                                validators=[MinValueValidator(0)])
    status = models.CharField('статус', max_length=16, choices=Status.choices, default=Status.DRAFT)
    rejection_reason = models.TextField('причина відхилення', blank=True)
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name='taught_courses', verbose_name='викладач',
                                limit_choices_to={'role': 'teacher'})
    category = models.ForeignKey(Category, on_delete=models.PROTECT,
                                 related_name='courses', verbose_name='категорія')
    created_at = models.DateTimeField('створено', auto_now_add=True)
    updated_at = models.DateTimeField('оновлено', auto_now=True)
    published_at = models.DateTimeField('опубліковано', null=True, blank=True)

    class Meta:
        verbose_name = 'курс'
        verbose_name_plural = 'курси'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    # ---- moderation workflow: DRAFT/REJECTED -> ON_REVIEW -> PUBLISHED / REJECTED ----
    def submit_for_review(self):
        if self.status not in (self.Status.DRAFT, self.Status.REJECTED):
            raise ValueError('Only a draft or rejected course can be submitted for review')
        self.status = self.Status.ON_REVIEW
        self.rejection_reason = ''
        self.save(update_fields=['status', 'rejection_reason', 'updated_at'])

    def approve(self):
        if self.status != self.Status.ON_REVIEW:
            raise ValueError('Only a course on review can be approved')
        self.status = self.Status.PUBLISHED
        self.published_at = timezone.now()
        self.save(update_fields=['status', 'published_at', 'updated_at'])

    def reject(self, reason: str):
        if self.status != self.Status.ON_REVIEW:
            raise ValueError('Only a course on review can be rejected')
        self.status = self.Status.REJECTED
        self.rejection_reason = reason
        self.save(update_fields=['status', 'rejection_reason', 'updated_at'])


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE,
                               related_name='modules', verbose_name='курс')
    title = models.CharField('назва', max_length=200)
    description = models.TextField('опис', blank=True)
    order = models.PositiveIntegerField('порядок', default=1)

    class Meta:
        verbose_name = 'модуль'
        verbose_name_plural = 'модулі'
        ordering = ['course', 'order']

    def __str__(self):
        return f'{self.course} — {self.order}. {self.title}'


class Lesson(models.Model):
    """Base lesson. Concrete content lives in VideoLesson / TextLesson / FileLesson
    (Django multi-table inheritance: one shared table + one table per type)."""

    class LessonType(models.TextChoices):
        VIDEO = 'video', 'Відео'
        TEXT = 'text', 'Текст'
        FILE = 'file', 'Файл'

    # set by each subclass, written to lesson_type on save
    TYPE: str = ''

    module = models.ForeignKey(Module, on_delete=models.CASCADE,
                               related_name='lessons', verbose_name='модуль')
    title = models.CharField('назва', max_length=200)
    order = models.PositiveIntegerField('порядок', default=1)
    duration_min = models.PositiveIntegerField('тривалість, хв', default=10)
    lesson_type = models.CharField('тип', max_length=8, choices=LessonType.choices, editable=False)

    class Meta:
        verbose_name = 'урок'
        verbose_name_plural = 'уроки'
        ordering = ['module', 'order']

    def __str__(self):
        return f'{self.order}. {self.title}'

    def save(self, *args, **kwargs):
        if self.TYPE:
            self.lesson_type = self.TYPE
        super().save(*args, **kwargs)


class VideoLesson(Lesson):
    TYPE = Lesson.LessonType.VIDEO

    video_url = models.URLField('посилання на відео')

    class Meta:
        verbose_name = 'відеоурок'
        verbose_name_plural = 'відеоуроки'


class TextLesson(Lesson):
    TYPE = Lesson.LessonType.TEXT

    body = models.TextField('текст уроку')

    class Meta:
        verbose_name = 'текстовий урок'
        verbose_name_plural = 'текстові уроки'


class FileLesson(Lesson):
    TYPE = Lesson.LessonType.FILE

    file = models.FileField('файл', upload_to='lessons/files/')

    class Meta:
        verbose_name = 'урок-файл'
        verbose_name_plural = 'уроки-файли'


class Quiz(models.Model):
    """Test at the end of a module (one per module)."""

    class GradingMode(models.TextChoices):
        AUTO = 'auto', 'Автоматична перевірка'
        MANUAL = 'manual', 'Перевірка викладачем'

    module = models.OneToOneField(Module, on_delete=models.CASCADE,
                                  related_name='quiz', verbose_name='модуль')
    title = models.CharField('назва', max_length=200)
    pass_score = models.PositiveSmallIntegerField(
        'прохідний бал, %', default=60, validators=[MinValueValidator(1), MaxValueValidator(100)])
    grading_mode = models.CharField('режим перевірки', max_length=8,
                                    choices=GradingMode.choices, default=GradingMode.AUTO)

    class Meta:
        verbose_name = 'тест'
        verbose_name_plural = 'тести'

    def __str__(self):
        return self.title


class Question(models.Model):
    class QuestionType(models.TextChoices):
        SINGLE = 'single', 'Одна правильна відповідь'
        MULTIPLE = 'multiple', 'Кілька правильних відповідей'
        OPEN = 'open', 'Відкрита відповідь'

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE,
                             related_name='questions', verbose_name='тест')
    text = models.TextField('питання')
    type = models.CharField('тип', max_length=8, choices=QuestionType.choices,
                            default=QuestionType.SINGLE)
    points = models.PositiveSmallIntegerField('бали', default=1)
    order = models.PositiveIntegerField('порядок', default=1)

    class Meta:
        verbose_name = 'питання'
        verbose_name_plural = 'питання'
        ordering = ['quiz', 'order']

    def __str__(self):
        return self.text[:60]


class AnswerOption(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE,
                                 related_name='options', verbose_name='питання')
    text = models.CharField('варіант', max_length=300)
    is_correct = models.BooleanField('правильний', default=False)

    class Meta:
        verbose_name = 'варіант відповіді'
        verbose_name_plural = 'варіанти відповіді'

    def __str__(self):
        return self.text
