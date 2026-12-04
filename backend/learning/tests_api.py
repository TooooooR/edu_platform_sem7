from rest_framework.test import APITestCase

from common.testing import make_course, make_user
from learning.models import QuizAttempt
from payments.models import Payment
from users.models import User


def answers_payload(quiz, correct=True, text='My answer'):
    answers = []
    for question in quiz.questions.prefetch_related('options'):
        options = [o.pk for o in question.options.all() if o.is_correct == correct]
        answers.append({'question': question.pk, 'options': options, 'text': text})
    return {'answers': answers}


class StudentLearningFlowApiTests(APITestCase):
    """Full student scenario over HTTP: enroll -> lessons -> quizzes -> teacher review -> certificate."""

    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.student = make_user('student@test.local')
        self.course = make_course(self.teacher, price=800, modules=2, lessons_per_module=1,
                                  manual_last_quiz=True)
        self.client.force_authenticate(self.student)

    def test_full_flow(self):
        enrolled = self.client.post(f'/api/courses/{self.course.pk}/enroll/')
        self.assertEqual(enrolled.status_code, 201)
        self.assertTrue(Payment.objects.filter(student=self.student, amount=800).exists())
        again = self.client.post(f'/api/courses/{self.course.pk}/enroll/')
        self.assertEqual((again.status_code, again.data['detail']), (400, 'Ви вже записані на цей курс'))

        first, second = self.course.modules.order_by('order')
        lesson = first.lessons.get()
        self.assertEqual(self.client.get(f'/api/lessons/{lesson.pk}/').data['content']['type'], 'text')
        progress = self.client.post(f'/api/lessons/{lesson.pk}/complete/').data['progress']
        self.assertEqual(progress, 25.0)  # module 1: lesson done (1 of 2) -> 0.5 / 2 modules

        quiz = self.client.get(f'/api/quizzes/{first.quiz.pk}/').data
        self.assertNotIn('is_correct', quiz['questions'][0]['options'][0])  # answers are hidden
        attempt = self.client.post(f'/api/quizzes/{first.quiz.pk}/submit/',
                                   answers_payload(first.quiz), format='json').data
        self.assertEqual(attempt['status'], 'passed')

        self.client.post(f'/api/lessons/{second.lessons.get().pk}/complete/')
        pending = self.client.post(f'/api/quizzes/{second.quiz.pk}/submit/',
                                   answers_payload(second.quiz), format='json').data
        self.assertEqual(pending['status'], 'pending_review')  # manual grading strategy

        # teacher reviews the open question
        self.client.force_authenticate(self.teacher)
        waiting = self.client.get('/api/teacher/attempts/?status=pending_review').data['results']
        self.assertEqual([a['id'] for a in waiting], [pending['id']])
        open_question = second.quiz.questions.get(type='open')
        reviewed = self.client.post(f"/api/teacher/attempts/{pending['id']}/review/",
                                    {'points': {str(open_question.pk): 2}}, format='json').data
        self.assertEqual(reviewed['status'], 'passed')

        # student: course completed, certificate issued (Observer)
        self.client.force_authenticate(self.student)
        tree = self.client.get(f'/api/me/enrollments/{self.course.pk}/').data
        self.assertEqual((tree['progress'], tree['status']), (100.0, 'completed'))
        self.assertTrue(all(m['quiz']['passed'] for m in tree['modules']))
        certificates = self.client.get('/api/me/certificates/').data
        self.assertEqual(certificates[0]['number'], tree['certificate_number'])

        review = self.client.post(f'/api/courses/{self.course.pk}/reviews/',
                                  {'rating': 5, 'comment': 'Супер'})
        self.assertEqual(review.status_code, 201)
        self.assertEqual(len(self.client.get(f'/api/courses/{self.course.pk}/reviews/').data), 1)

    def test_content_requires_enrollment(self):
        lesson = self.course.modules.first().lessons.get()
        self.assertEqual(self.client.get(f'/api/lessons/{lesson.pk}/').status_code, 403)
        self.assertEqual(self.client.post(f'/api/courses/{self.course.pk}/reviews/',
                                          {'rating': 5}).status_code, 403)
        self.client.force_authenticate(self.teacher)  # the course teacher can preview lessons
        self.assertEqual(self.client.get(f'/api/lessons/{lesson.pk}/').status_code, 200)

    def test_recommendations_and_history(self):
        make_course(self.teacher, title='Another course', modules=1)
        self.client.post(f'/api/courses/{self.course.pk}/enroll/')
        history = self.client.get('/api/me/enrollments/').data
        self.assertEqual([e['course']['title'] for e in history], ['Test course'])
        recommended = self.client.get('/api/me/recommendations/').data
        self.assertEqual([c['title'] for c in recommended], ['Another course'])

    def test_teacher_cannot_review_foreign_attempts(self):
        self.client.post(f'/api/courses/{self.course.pk}/enroll/')
        quiz = self.course.modules.last().quiz
        attempt = self.client.post(f'/api/quizzes/{quiz.pk}/submit/', answers_payload(quiz),
                                   format='json').data
        self.client.force_authenticate(make_user('other@test.local', User.Role.TEACHER))
        response = self.client.post(f"/api/teacher/attempts/{attempt['id']}/review/",
                                    {'points': {}}, format='json')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(QuizAttempt.objects.get(pk=attempt['id']).status, 'pending_review')


class LandingApiTests(APITestCase):
    """Public data for the landing page: platform stats, teachers, latest reviews."""

    def test_public_stats_teachers_and_reviews(self):
        from learning.models import Review
        from learning.services import EnrollmentService

        teacher = make_user('teacher@test.local', User.Role.TEACHER)
        student = make_user('student@test.local')
        course = make_course(teacher, modules=1)
        EnrollmentService().enroll(student, course)
        Review.objects.create(student=student, course=course, rating=4, comment='Корисно')
        other = make_user('other@test.local')
        EnrollmentService().enroll(other, course)
        Review.objects.create(student=other, course=course, rating=2, comment='Не сподобалось')

        stats = self.client.get('/api/stats/').data
        self.assertEqual((stats['courses'], stats['teachers'], stats['students'], stats['avg_rating']),
                         (1, 1, 2, 3.0))

        teachers = self.client.get('/api/teachers/').data
        self.assertEqual(teachers[0]['courses_count'], 1)
        self.assertEqual(teachers[0]['students_count'], 2)

        # only positive reviews reach the landing page
        reviews = self.client.get('/api/reviews/latest/').data
        self.assertEqual([(r['course'], r['rating']) for r in reviews], [(course.title, 4)])


class NotFoundMessageTests(APITestCase):
    def test_not_found_is_localized(self):
        self.client.force_authenticate(make_user('student@test.local'))
        response = self.client.get('/api/me/enrollments/999/')
        self.assertEqual(response.status_code, 404)
        self.assertNotIn('Enrollment', str(response.data['detail']))
