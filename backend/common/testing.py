"""Helpers for building test data in unit tests."""

from decimal import Decimal

from courses.models import Category, Course, Question, Quiz
from courses.services import CourseService
from users.models import User


def make_user(email: str, role: str = User.Role.STUDENT) -> User:
    return User.objects.create_user(email=email, password='test-pass-123',
                                    first_name=email.split('@')[0], last_name='Test', role=role)


def make_category(slug: str = 'programming') -> Category:
    category, _ = Category.objects.get_or_create(slug=slug, defaults={'name': slug.title()})
    return category


def make_course(teacher: User, *, title: str = 'Test course', price: int = 100, modules: int = 2,
                lessons_per_module: int = 2, manual_last_quiz: bool = False,
                category: Category | None = None, publish: bool = True) -> Course:
    """Build a course through CourseService (so the Factory Method is used too).

    Every module has `lessons_per_module` text lessons of 10 minutes and a quiz with
    one single-choice question (1 point). With `manual_last_quiz` the last quiz is
    graded manually and gets an extra open question (2 points).
    """
    service = CourseService()
    course = service.create_course(teacher, {
        'title': title, 'description': 'Test', 'price': Decimal(price),
        'category': category or make_category(),
    })
    for m in range(1, modules + 1):
        module = service.add_module(course, f'Module {m}')
        for i in range(1, lessons_per_module + 1):
            service.add_lesson(module, 'text', {'title': f'Lesson {m}.{i}', 'body': 'Text',
                                                'duration_min': 10})
        manual = manual_last_quiz and m == modules
        questions = [{'text': 'Pick the right one', 'type': Question.QuestionType.SINGLE, 'points': 1,
                      'options': [{'text': 'Right', 'is_correct': True}, {'text': 'Wrong'}]}]
        if manual:
            questions.append({'text': 'Explain', 'type': Question.QuestionType.OPEN, 'points': 2})
        service.add_quiz(module, f'Quiz {m}', questions, pass_score=50,
                         grading_mode=Quiz.GradingMode.MANUAL if manual else Quiz.GradingMode.AUTO)
    if publish:
        course.status = Course.Status.PUBLISHED
        course.save()
    return course


def answers_for(quiz: Quiz, correct: bool = True, open_text: str = 'My answer') -> dict:
    """Build the `answers` payload for LearningService.submit_quiz()."""
    answers = {}
    for question in quiz.questions.prefetch_related('options'):
        if question.type == Question.QuestionType.OPEN:
            answers[question.pk] = {'text': open_text}
        else:
            options = [o.pk for o in question.options.all() if o.is_correct == correct]
            answers[question.pk] = {'options': options[:1] if not correct else options}
    return answers
