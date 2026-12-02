"""Course management use cases (teacher cabinet)."""

from django.db import transaction
from django.db.models import Max

from common.exceptions import AccessDenied, DomainError

from .factories import LessonFactory, get_lesson_factory
from .models import AnswerOption, Course, Lesson, Module, Question, Quiz


class CourseService:
    EDITABLE_STATUSES = (Course.Status.DRAFT, Course.Status.REJECTED)

    def create_course(self, teacher, data: dict) -> Course:
        if not teacher.is_teacher:
            raise AccessDenied('Створювати курси можуть лише викладачі')
        return Course.objects.create(teacher=teacher, status=Course.Status.DRAFT, **data)

    def delete_course(self, course: Course) -> None:
        if course.status != Course.Status.DRAFT:
            raise DomainError('Видалити можна лише курс у статусі «Чернетка»')
        course.delete()

    def add_module(self, course: Course, title: str, description: str = '') -> Module:
        self._check_editable(course)
        current = course.modules.aggregate(max_order=Max('order'))['max_order']
        return Module.objects.create(course=course, title=title, description=description,
                                     order=(current or 0) + 1)

    def add_lesson(self, module: Module, lesson_type: str, data: dict) -> Lesson:
        self._check_editable(module.course)
        factory = self.get_factory(lesson_type)
        return factory.add_lesson(module, data)

    LESSON_TYPE_FIELDS = {
        Lesson.LessonType.VIDEO: ['video_url'],
        Lesson.LessonType.TEXT: ['body'],
        Lesson.LessonType.FILE: ['file'],
    }
    COMMON_LESSON_FIELDS = ['title', 'duration_min', 'order']

    def update_lesson(self, lesson: Lesson, data: dict) -> Lesson:
        self._check_editable(lesson.module.course)
        concrete = lesson.as_concrete()
        allowed = self.COMMON_LESSON_FIELDS + self.LESSON_TYPE_FIELDS[concrete.lesson_type]
        for name in allowed:
            if name in data:
                setattr(concrete, name, data[name])
        concrete.full_clean()
        concrete.save()
        return concrete

    @transaction.atomic
    def add_quiz(self, module: Module, title: str, questions: list[dict],
                 pass_score: int = 60, grading_mode: str = Quiz.GradingMode.AUTO) -> Quiz:
        """questions: [{'text', 'type', 'points', 'options': [{'text', 'is_correct'}]}]"""
        self._check_editable(module.course)
        if hasattr(module, 'quiz'):
            raise DomainError('У цьому модулі вже є тест')
        has_open = any(q.get('type') == Question.QuestionType.OPEN for q in questions)
        if has_open and grading_mode == Quiz.GradingMode.AUTO:
            raise DomainError('Для відкритих питань потрібна перевірка викладачем')

        quiz = Quiz.objects.create(module=module, title=title, pass_score=pass_score,
                                   grading_mode=grading_mode)
        for order, q in enumerate(questions, start=1):
            question = Question.objects.create(
                quiz=quiz, order=order, text=q['text'],
                type=q.get('type', Question.QuestionType.SINGLE), points=q.get('points', 1))
            for option in q.get('options', []):
                AnswerOption.objects.create(question=question, text=option['text'],
                                            is_correct=option.get('is_correct', False))
        return quiz

    def submit_for_review(self, course: Course) -> None:
        if not course.modules.exists():
            raise DomainError('Перед модерацією додайте до курсу хоча б один модуль')
        try:
            course.submit_for_review()
        except ValueError as exc:
            raise DomainError(str(exc)) from exc

    @staticmethod
    def get_factory(lesson_type: str) -> LessonFactory:
        return get_lesson_factory(lesson_type)

    def ensure_editable(self, course: Course) -> None:
        self._check_editable(course)

    def _check_editable(self, course: Course) -> None:
        if course.status not in self.EDITABLE_STATUSES:
            raise DomainError('Редагувати можна лише чернетку або відхилений курс')
