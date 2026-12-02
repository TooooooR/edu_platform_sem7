"""Learning use cases: enrollment, lessons, quizzes, teacher review, recommendations."""

from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone

from common.exceptions import AccessDenied, DomainError
from courses.models import Course, Lesson, Question, Quiz
from payments.services import PaymentService

from .events import EventType, LearningEvent, LearningEventPublisher, learning_publisher
from .grading import finalize_attempt
from .models import Enrollment, LessonProgress, QuizAttempt, Review, StudentAnswer

ATTEMPT_EVENTS = {
    QuizAttempt.Status.PASSED: EventType.QUIZ_PASSED,
    QuizAttempt.Status.FAILED: EventType.QUIZ_FAILED,
    QuizAttempt.Status.PENDING_REVIEW: EventType.QUIZ_PENDING_REVIEW,
}


def get_enrollment(student, course: Course) -> Enrollment:
    try:
        return Enrollment.objects.select_related('course', 'student').get(student=student, course=course)
    except Enrollment.DoesNotExist:
        raise AccessDenied('Ви не записані на цей курс') from None


class EnrollmentService:
    def __init__(self, payment_service: PaymentService | None = None):
        # dependency is injected so it can be replaced (e.g. in tests)
        self.payment_service = payment_service or PaymentService()

    @transaction.atomic
    def enroll(self, student, course: Course) -> Enrollment:
        if not student.is_student:
            raise AccessDenied('Записуватися на курси можуть лише студенти')
        if course.status != Course.Status.PUBLISHED:
            raise DomainError('Курс не опублікований')
        if Enrollment.objects.filter(student=student, course=course).exists():
            raise DomainError('Ви вже записані на цей курс')

        if course.price > 0:
            self.payment_service.process_payment(student, course)
        return Enrollment.objects.create(student=student, course=course)


class LearningService:
    def __init__(self, publisher: LearningEventPublisher | None = None):
        self.publisher = publisher or learning_publisher

    def complete_lesson(self, student, lesson: Lesson) -> Enrollment:
        enrollment = get_enrollment(student, lesson.module.course)
        _, created = LessonProgress.objects.get_or_create(enrollment=enrollment, lesson=lesson)
        if created:
            self.publisher.notify(LearningEvent(EventType.LESSON_COMPLETED, enrollment,
                                                {'lesson': lesson.title}))
        return enrollment

    @transaction.atomic
    def submit_quiz(self, student, quiz: Quiz, answers: dict) -> QuizAttempt:
        """answers: {question_id: {'options': [option_id, ...], 'text': '...'}}"""
        enrollment = get_enrollment(student, quiz.module.course)
        if QuizAttempt.objects.filter(student=student, quiz=quiz,
                                      status=QuizAttempt.Status.PENDING_REVIEW).exists():
            raise DomainError('Попередня спроба ще очікує перевірки викладачем')

        attempt = QuizAttempt.objects.create(quiz=quiz, student=student)
        for question in quiz.questions.prefetch_related('options'):
            given = answers.get(question.pk) or answers.get(str(question.pk)) or {}
            answer = StudentAnswer.objects.create(attempt=attempt, question=question,
                                                  text_answer=given.get('text', ''))
            if question.type != Question.QuestionType.OPEN:
                valid_ids = {option.pk for option in question.options.all()}
                answer.selected_options.set([pk for pk in given.get('options', []) if pk in valid_ids])

        quiz.grade(attempt)  # Strategy: the quiz delegates grading to its strategy
        self._notify_attempt(attempt, enrollment)
        return attempt

    @transaction.atomic
    def review_attempt(self, teacher, attempt: QuizAttempt, points: dict) -> QuizAttempt:
        """points: {question_id: awarded_points} for the open questions of the attempt."""
        course = attempt.quiz.module.course
        if course.teacher_id != teacher.pk:
            raise AccessDenied('Перевіряти спробу може лише викладач курсу')
        if attempt.status != QuizAttempt.Status.PENDING_REVIEW:
            raise DomainError('Цю спробу вже оцінено')

        for answer in attempt.answers.select_related('question'):
            if answer.question.type != Question.QuestionType.OPEN:
                continue
            value = points.get(answer.question_id, points.get(str(answer.question_id)))
            if value is None or not 0 <= int(value) <= answer.question.points:
                raise DomainError(f'Бали за питання {answer.question_id} мають бути '
                                  f'від 0 до {answer.question.points}')
            answer.awarded_points = int(value)
            answer.save(update_fields=['awarded_points'])

        finalize_attempt(attempt)
        attempt.reviewed_by = teacher
        attempt.reviewed_at = timezone.now()
        attempt.save()
        self._notify_attempt(attempt, get_enrollment(attempt.student, course))
        return attempt

    def rate_course(self, student, course: Course, rating: int, comment: str = '') -> Review:
        get_enrollment(student, course)
        if Review.objects.filter(student=student, course=course).exists():
            raise DomainError('Ви вже залишили відгук про цей курс')
        return Review.objects.create(student=student, course=course, rating=rating, comment=comment)

    def _notify_attempt(self, attempt: QuizAttempt, enrollment: Enrollment) -> None:
        self.publisher.notify(LearningEvent(ATTEMPT_EVENTS[attempt.status], enrollment,
                                            {'quiz': attempt.quiz.title, 'score': attempt.percent}))


class RecommendationService:
    """Recommends popular courses from the categories the student already studies,
    topped up with the most popular courses overall."""

    def recommend_for(self, student, limit: int = 4) -> list[Course]:
        enrolled_ids = list(student.enrollments.values_list('course_id', flat=True))
        categories = Course.objects.filter(pk__in=enrolled_ids).values_list('category_id', flat=True)

        candidates = (Course.objects.filter(status=Course.Status.PUBLISHED)
                      .exclude(pk__in=enrolled_ids)
                      .select_related('teacher', 'category')
                      .annotate(popularity=Count('enrollments', distinct=True),
                                avg_rating=Avg('reviews__rating')))

        result = list(candidates.filter(category_id__in=categories)
                      .order_by('-popularity', '-avg_rating')[:limit])
        if len(result) < limit:
            result += list(candidates.exclude(pk__in=[c.pk for c in result])
                           .order_by('-popularity', '-avg_rating')[:limit - len(result)])
        return result
