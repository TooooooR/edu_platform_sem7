from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from courses.models import AnswerOption, Course, Lesson, Question, Quiz


class Enrollment(models.Model):
    """A student's enrollment in a course; stores overall progress."""

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Навчається'
        COMPLETED = 'completed', 'Завершив'

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='enrollments', verbose_name='студент')
    course = models.ForeignKey(Course, on_delete=models.CASCADE,
                               related_name='enrollments', verbose_name='курс')
    status = models.CharField('статус', max_length=16, choices=Status.choices, default=Status.ACTIVE)
    progress = models.FloatField('прогрес, %', default=0)
    enrolled_at = models.DateTimeField('дата запису', auto_now_add=True)
    completed_at = models.DateTimeField('дата завершення', null=True, blank=True)

    class Meta:
        verbose_name = 'запис на курс'
        verbose_name_plural = 'записи на курси'
        ordering = ['-enrolled_at']
        constraints = [
            models.UniqueConstraint(fields=['student', 'course'], name='unique_enrollment'),
        ]

    def __str__(self):
        return f'{self.student} → {self.course}'


class LessonProgress(models.Model):
    """Mark that a student has completed a lesson."""

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE,
                                   related_name='lesson_progress', verbose_name='запис на курс')
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE,
                               related_name='progress_records', verbose_name='урок')
    completed_at = models.DateTimeField('пройдено', auto_now_add=True)

    class Meta:
        verbose_name = 'пройдений урок'
        verbose_name_plural = 'пройдені уроки'
        constraints = [
            models.UniqueConstraint(fields=['enrollment', 'lesson'], name='unique_lesson_progress'),
        ]

    def __str__(self):
        return f'{self.enrollment.student} — {self.lesson}'


class QuizAttempt(models.Model):
    class Status(models.TextChoices):
        PENDING_REVIEW = 'pending_review', 'Очікує перевірки'
        PASSED = 'passed', 'Складено'
        FAILED = 'failed', 'Не складено'

    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE,
                             related_name='attempts', verbose_name='тест')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='quiz_attempts', verbose_name='студент')
    score = models.PositiveIntegerField('набрано балів', default=0)
    max_score = models.PositiveIntegerField('максимум балів', default=0)
    status = models.CharField('статус', max_length=16, choices=Status.choices,
                              default=Status.PENDING_REVIEW)
    submitted_at = models.DateTimeField('надіслано', auto_now_add=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name='reviewed_attempts',
                                    verbose_name='перевірив')
    reviewed_at = models.DateTimeField('перевірено', null=True, blank=True)

    class Meta:
        verbose_name = 'спроба тесту'
        verbose_name_plural = 'спроби тестів'
        ordering = ['-submitted_at']

    def __str__(self):
        return f'{self.student} — {self.quiz} ({self.get_status_display()})'

    @property
    def percent(self) -> float:
        return round(self.score * 100 / self.max_score, 1) if self.max_score else 0.0


class StudentAnswer(models.Model):
    attempt = models.ForeignKey(QuizAttempt, on_delete=models.CASCADE,
                                related_name='answers', verbose_name='спроба')
    question = models.ForeignKey(Question, on_delete=models.CASCADE,
                                 related_name='student_answers', verbose_name='питання')
    selected_options = models.ManyToManyField(AnswerOption, blank=True,
                                              verbose_name='обрані варіанти')
    text_answer = models.TextField('текстова відповідь', blank=True)
    # None = not graded yet (open question waiting for the teacher)
    awarded_points = models.PositiveSmallIntegerField('нараховано балів', null=True, blank=True)

    class Meta:
        verbose_name = 'відповідь студента'
        verbose_name_plural = 'відповіді студентів'
        constraints = [
            models.UniqueConstraint(fields=['attempt', 'question'], name='unique_answer_per_question'),
        ]

    def __str__(self):
        return f'{self.attempt} — {self.question}'


class Certificate(models.Model):
    enrollment = models.OneToOneField(Enrollment, on_delete=models.CASCADE,
                                      related_name='certificate', verbose_name='запис на курс')
    number = models.CharField('номер', max_length=32, unique=True)
    issued_at = models.DateTimeField('дата видачі', auto_now_add=True)

    class Meta:
        verbose_name = 'сертифікат'
        verbose_name_plural = 'сертифікати'
        ordering = ['-issued_at']

    def __str__(self):
        return f'Сертифікат №{self.number}'


class Review(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='reviews', verbose_name='студент')
    course = models.ForeignKey(Course, on_delete=models.CASCADE,
                               related_name='reviews', verbose_name='курс')
    rating = models.PositiveSmallIntegerField(
        'оцінка', validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField('коментар', blank=True)
    created_at = models.DateTimeField('створено', auto_now_add=True)

    class Meta:
        verbose_name = 'відгук'
        verbose_name_plural = 'відгуки'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['student', 'course'], name='unique_review'),
        ]

    def __str__(self):
        return f'{self.course} — {self.rating}★'
