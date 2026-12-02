from decimal import Decimal

from django.core import mail
from django.test import TestCase

from common.exceptions import AccessDenied, DomainError
from common.testing import answers_for, make_category, make_course, make_user
from courses.models import Course
from learning.events import EventType, LearningEvent, LearningEventPublisher, LearningObserver
from learning.grading import AutoGradingStrategy, ManualGradingStrategy
from learning.models import Certificate, Enrollment, QuizAttempt
from learning.services import EnrollmentService, LearningService, RecommendationService
from payments.models import Payment
from users.models import User


class StrategyTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.student = make_user('student@test.local')
        self.course = make_course(self.teacher, modules=2, manual_last_quiz=True)
        Enrollment.objects.create(student=self.student, course=self.course)
        self.auto_quiz = self.course.modules.first().quiz
        self.manual_quiz = self.course.modules.last().quiz
        self.service = LearningService()

    def test_quiz_picks_strategy_by_grading_mode(self):
        self.assertIsInstance(self.auto_quiz.get_grading_strategy(), AutoGradingStrategy)
        self.assertIsInstance(self.manual_quiz.get_grading_strategy(), ManualGradingStrategy)

    def test_auto_grading_pass_and_fail(self):
        passed = self.service.submit_quiz(self.student, self.auto_quiz, answers_for(self.auto_quiz))
        self.assertEqual((passed.status, passed.percent), (QuizAttempt.Status.PASSED, 100.0))

        failed = self.service.submit_quiz(self.student, self.auto_quiz,
                                          answers_for(self.auto_quiz, correct=False))
        self.assertEqual((failed.status, failed.score), (QuizAttempt.Status.FAILED, 0))

    def test_manual_grading_waits_for_teacher(self):
        attempt = self.service.submit_quiz(self.student, self.manual_quiz, answers_for(self.manual_quiz))
        self.assertEqual(attempt.status, QuizAttempt.Status.PENDING_REVIEW)
        self.assertEqual((attempt.score, attempt.max_score), (1, 3))  # closed question already scored

        with self.assertRaises(DomainError):  # cannot resubmit while waiting
            self.service.submit_quiz(self.student, self.manual_quiz, answers_for(self.manual_quiz))

        open_question = self.manual_quiz.questions.get(type='open')
        self.service.review_attempt(self.teacher, attempt, {open_question.pk: 2})
        attempt.refresh_from_db()
        self.assertEqual((attempt.status, attempt.score), (QuizAttempt.Status.PASSED, 3))
        self.assertEqual(attempt.reviewed_by, self.teacher)

    def test_only_course_teacher_can_review(self):
        other = make_user('other@test.local', User.Role.TEACHER)
        attempt = self.service.submit_quiz(self.student, self.manual_quiz, answers_for(self.manual_quiz))
        with self.assertRaises(AccessDenied):
            self.service.review_attempt(other, attempt, {})


class RecordingObserver(LearningObserver):
    def __init__(self, name, log):
        self.name, self.log = name, log

    def update(self, event):
        self.log.append((self.name, event.type))


class ObserverTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.student = make_user('student@test.local')

    def test_publisher_notifies_subscribers_in_order(self):
        log = []
        publisher = LearningEventPublisher()
        first, second = RecordingObserver('first', log), RecordingObserver('second', log)
        publisher.subscribe(first)
        publisher.subscribe(second)
        publisher.subscribe(first)  # subscribing twice has no effect
        publisher.notify(LearningEvent(EventType.LESSON_COMPLETED, enrollment=None))
        publisher.unsubscribe(first)
        publisher.notify(LearningEvent(EventType.QUIZ_PASSED, enrollment=None))
        self.assertEqual(log, [('first', 'lesson_completed'), ('second', 'lesson_completed'),
                               ('second', 'quiz_passed')])

    def test_finishing_course_updates_progress_and_issues_certificate(self):
        course = make_course(self.teacher, modules=2, lessons_per_module=1)
        enrollment = Enrollment.objects.create(student=self.student, course=course)
        service = LearningService()  # application publisher with the real observers

        for module in course.modules.all():
            service.complete_lesson(self.student, module.lessons.get())
            service.submit_quiz(self.student, module.quiz, answers_for(module.quiz))
            if module.order == 1:
                enrollment.refresh_from_db()
                self.assertEqual(enrollment.progress, 50.0)  # ProgressObserver

        enrollment.refresh_from_db()
        self.assertEqual(enrollment.progress, 100.0)
        self.assertEqual(enrollment.status, Enrollment.Status.COMPLETED)
        self.assertTrue(Certificate.objects.filter(enrollment=enrollment).exists())  # CertificateObserver
        subjects = [message.subject for message in mail.outbox]  # NotificationObserver
        self.assertIn('Сертифікат отримано', subjects)
        self.assertEqual(subjects.count('Тест складено'), 2)

    def test_completing_same_lesson_twice_sends_one_event(self):
        course = make_course(self.teacher, modules=1, lessons_per_module=1)
        Enrollment.objects.create(student=self.student, course=course)
        log = []
        publisher = LearningEventPublisher()
        publisher.subscribe(RecordingObserver('obs', log))
        lesson = course.modules.get().lessons.get()
        LearningService(publisher).complete_lesson(self.student, lesson)
        LearningService(publisher).complete_lesson(self.student, lesson)
        self.assertEqual(log, [('obs', 'lesson_completed')])


class EnrollmentServiceTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.student = make_user('student@test.local')
        self.course = make_course(self.teacher, price=1500, modules=1)
        self.service = EnrollmentService()

    def test_enroll_creates_simulated_payment(self):
        enrollment = self.service.enroll(self.student, self.course)
        payment = Payment.objects.get(student=self.student, course=self.course)
        self.assertEqual(enrollment.status, Enrollment.Status.ACTIVE)
        self.assertEqual((payment.amount, payment.status), (Decimal('1500'), Payment.Status.SUCCESS))

    def test_free_course_has_no_payment(self):
        free = make_course(self.teacher, title='Free', price=0, modules=1)
        self.service.enroll(self.student, free)
        self.assertFalse(Payment.objects.exists())

    def test_business_rules(self):
        self.service.enroll(self.student, self.course)
        with self.assertRaises(DomainError):
            self.service.enroll(self.student, self.course)  # twice
        with self.assertRaises(AccessDenied):
            self.service.enroll(self.teacher, self.course)  # not a student
        draft = make_course(self.teacher, title='Draft', modules=1, publish=False)
        with self.assertRaises(DomainError):
            self.service.enroll(self.student, draft)  # not published

    def test_learning_requires_enrollment(self):
        lesson = self.course.modules.get().lessons.first()
        with self.assertRaises(AccessDenied):
            LearningService().complete_lesson(self.student, lesson)


class RecommendationTests(TestCase):
    def test_recommends_same_category_first_and_skips_enrolled(self):
        teacher = make_user('teacher@test.local', User.Role.TEACHER)
        student = make_user('student@test.local')
        design = make_category('design')
        taken = make_course(teacher, title='Python 1', modules=1)
        same_category = make_course(teacher, title='Python 2', modules=1)
        other_category = make_course(teacher, title='Figma', modules=1, category=design)
        make_course(teacher, title='Draft', modules=1, publish=False)
        Enrollment.objects.create(student=student, course=taken)

        result = RecommendationService().recommend_for(student, limit=3)
        self.assertEqual([c.title for c in result], [same_category.title, other_category.title])
        self.assertNotIn(Course.Status.DRAFT, [c.status for c in result])
