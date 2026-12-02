"""
GoF Strategy — grading a quiz attempt.

Quiz (Context) does not know how an attempt is graded; it picks a strategy by
its `grading_mode` and calls `strategy.grade(attempt)`:

* AutoGradingStrategy   — everything is checked automatically, the result is final.
* ManualGradingStrategy — closed questions are checked automatically, open ones
  wait for the teacher (status PENDING_REVIEW).
"""

from abc import ABC, abstractmethod

from django.db.models import Sum

from courses.models import Question, Quiz

from .models import QuizAttempt, StudentAnswer


def score_closed_answer(answer: StudentAnswer) -> int:
    """All-or-nothing: full points only if exactly the correct options are selected."""
    question = answer.question
    correct = {option.pk for option in question.options.all() if option.is_correct}
    selected = {option.pk for option in answer.selected_options.all()}
    return question.points if selected and selected == correct else 0


def awarded_total(attempt: QuizAttempt) -> int:
    # always query the database: attempt.answers may hold a stale prefetch cache
    total = StudentAnswer.objects.filter(attempt=attempt).aggregate(total=Sum('awarded_points'))['total']
    return total or 0


def finalize_attempt(attempt: QuizAttempt) -> None:
    """Sum the awarded points and decide PASSED / FAILED by the quiz pass score."""
    attempt.score = awarded_total(attempt)
    attempt.max_score = attempt.quiz.get_max_score()
    passed = attempt.percent >= attempt.quiz.pass_score
    attempt.status = QuizAttempt.Status.PASSED if passed else QuizAttempt.Status.FAILED


class GradingStrategy(ABC):
    """Strategy interface."""

    @abstractmethod
    def grade(self, attempt: QuizAttempt) -> None:
        """Set awarded points for answers and the attempt status, then save."""

    @staticmethod
    def _answers(attempt: QuizAttempt):
        return attempt.answers.select_related('question').prefetch_related(
            'selected_options', 'question__options')


class AutoGradingStrategy(GradingStrategy):
    def grade(self, attempt: QuizAttempt) -> None:
        for answer in self._answers(attempt):
            is_open = answer.question.type == Question.QuestionType.OPEN
            answer.awarded_points = 0 if is_open else score_closed_answer(answer)
            answer.save(update_fields=['awarded_points'])
        finalize_attempt(attempt)
        attempt.save()


class ManualGradingStrategy(GradingStrategy):
    def grade(self, attempt: QuizAttempt) -> None:
        has_open = False
        for answer in self._answers(attempt):
            if answer.question.type == Question.QuestionType.OPEN:
                answer.awarded_points = None  # the teacher will grade it
                has_open = True
            else:
                answer.awarded_points = score_closed_answer(answer)
            answer.save(update_fields=['awarded_points'])

        if has_open:
            attempt.score = awarded_total(attempt)
            attempt.max_score = attempt.quiz.get_max_score()
            attempt.status = QuizAttempt.Status.PENDING_REVIEW
        else:
            finalize_attempt(attempt)
        attempt.save()


GRADING_STRATEGIES: dict[str, type[GradingStrategy]] = {
    Quiz.GradingMode.AUTO: AutoGradingStrategy,
    Quiz.GradingMode.MANUAL: ManualGradingStrategy,
}


def get_grading_strategy(grading_mode: str) -> GradingStrategy:
    return GRADING_STRATEGIES[grading_mode]()
