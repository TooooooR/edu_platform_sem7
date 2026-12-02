from rest_framework.test import APITestCase

from common.testing import make_category, make_course, make_user
from courses.models import Course, Lesson
from users.models import User


class CatalogApiTests(APITestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        design = make_category('design')
        self.python = make_course(self.teacher, title='Python basics', price=1000)
        self.figma = make_course(self.teacher, title='Figma', price=500, category=design)
        self.draft = make_course(self.teacher, title='Secret draft', publish=False)
        self.figma.level = Course.Level.ADVANCED
        self.figma.save()

    def titles(self, url):
        return [c['title'] for c in self.client.get(url).data['results']]

    def test_catalog_shows_only_published_courses_to_guests(self):
        self.assertCountEqual(self.titles('/api/courses/'), ['Python basics', 'Figma'])
        self.assertEqual(self.client.get(f'/api/courses/{self.draft.pk}/').status_code, 404)

    def test_filters_and_search(self):
        self.assertEqual(self.titles('/api/courses/?category=design'), ['Figma'])
        self.assertEqual(self.titles('/api/courses/?level=advanced'), ['Figma'])
        self.assertEqual(self.titles('/api/courses/?search=python'), ['Python basics'])
        self.assertEqual(self.titles('/api/courses/?max_price=600'), ['Figma'])
        self.assertCountEqual(self.titles(f'/api/courses/?teacher={self.teacher.pk}'), ['Python basics', 'Figma'])

    def test_course_programme_preview(self):
        data = self.client.get(f'/api/courses/{self.python.pk}/').data
        self.assertEqual(len(data['modules']), 2)
        self.assertEqual(len(data['modules'][0]['lessons']), 2)
        self.assertEqual(data['modules'][0]['quiz']['questions_count'], 1)
        self.assertEqual(data['duration_min'], 44)  # Composite
        self.assertFalse(data['is_enrolled'])
        self.assertNotIn('body', data['modules'][0]['lessons'][0])  # no lesson content for guests

    def test_guest_cannot_enroll(self):
        self.assertEqual(self.client.post(f'/api/courses/{self.python.pk}/enroll/').status_code, 401)

    def test_teacher_cannot_enroll(self):
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.post(f'/api/courses/{self.python.pk}/enroll/').status_code, 403)


class TeacherCabinetApiTests(APITestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.client.force_authenticate(self.teacher)
        self.category = make_category()

    def test_build_course_and_send_to_moderation(self):
        course = self.client.post('/api/teacher/courses/', {
            'title': 'New course', 'description': 'About', 'level': 'beginner',
            'price': '300.00', 'category': self.category.pk}).data
        self.assertEqual(course['status'], 'draft')

        module = self.client.post('/api/teacher/modules/', {'course': course['id'], 'title': 'Intro'}).data
        video = self.client.post('/api/teacher/lessons/', {
            'module': module['id'], 'lesson_type': 'video', 'title': 'Welcome',
            'video_url': 'https://example.com/v.mp4'}).data
        text = self.client.post('/api/teacher/lessons/', {
            'module': module['id'], 'lesson_type': 'text', 'title': 'Notes', 'body': 'Read me'}).data
        self.assertEqual((video['content']['type'], text['order']), ('video', 2))  # Factory Method

        missing = self.client.post('/api/teacher/lessons/', {
            'module': module['id'], 'lesson_type': 'text', 'title': 'No body'})
        self.assertEqual(missing.status_code, 400)

        quiz = self.client.post('/api/teacher/quizzes/', {
            'module': module['id'], 'title': 'Check', 'pass_score': 50, 'grading_mode': 'auto',
            'questions': [{'text': '2+2?', 'type': 'single', 'points': 1,
                           'options': [{'text': '4', 'is_correct': True}, {'text': '5'}]}]},
            format='json')
        self.assertEqual(quiz.status_code, 201)
        self.assertTrue(quiz.data['questions'][0]['options'][0]['is_correct'])

        submitted = self.client.post(f"/api/teacher/courses/{course['id']}/submit-review/")
        self.assertEqual(submitted.data['status'], 'on_review')

        # the course on review cannot be edited
        locked = self.client.patch(f"/api/teacher/lessons/{text['id']}/", {'title': 'Changed'})
        self.assertEqual(locked.status_code, 400)
        self.assertIn('detail', locked.data)

    def test_update_lesson_type_specific_field(self):
        course = make_course(self.teacher, modules=1, lessons_per_module=1, publish=False)
        lesson = Lesson.objects.get(module__course=course)
        response = self.client.patch(f'/api/teacher/lessons/{lesson.pk}/', {'body': 'Updated text'})
        self.assertEqual(response.data['content']['body'], 'Updated text')

    def test_teacher_sees_only_own_courses(self):
        other = make_user('other@test.local', User.Role.TEACHER)
        foreign = make_course(other, title='Foreign', publish=False)
        make_course(self.teacher, title='Mine', publish=False)
        titles = [c['title'] for c in self.client.get('/api/teacher/courses/').data]
        self.assertEqual(titles, ['Mine'])
        self.assertEqual(self.client.get(f'/api/teacher/courses/{foreign.pk}/').status_code, 404)
        module = self.client.post('/api/teacher/modules/', {'course': foreign.pk, 'title': 'Hack'})
        self.assertEqual(module.status_code, 400)

    def test_students_have_no_access_to_teacher_cabinet(self):
        self.client.force_authenticate(make_user('student@test.local'))
        self.assertEqual(self.client.get('/api/teacher/courses/').status_code, 403)

    def test_only_draft_can_be_deleted(self):
        course = make_course(self.teacher, publish=True)
        self.assertEqual(self.client.delete(f'/api/teacher/courses/{course.pk}/').status_code, 400)
        draft = make_course(self.teacher, title='Draft', publish=False)
        self.assertEqual(self.client.delete(f'/api/teacher/courses/{draft.pk}/').status_code, 204)
