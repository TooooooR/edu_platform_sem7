import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from common.exceptions import DomainError
from common.testing import make_course, make_user
from courses.factories import (
    FileLessonFactory, TextLessonFactory, VideoLessonFactory, get_lesson_factory,
)
from courses.models import Course, FileLesson, Lesson, Quiz, TextLesson, VideoLesson
from courses.services import CourseService
from learning.models import Enrollment, LessonProgress, QuizAttempt
from users.models import User


class FactoryMethodTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.course = make_course(self.teacher, modules=1, lessons_per_module=0, publish=False)
        self.module = self.course.modules.get()

    def test_factory_is_chosen_by_lesson_type(self):
        self.assertIsInstance(get_lesson_factory('video'), VideoLessonFactory)
        self.assertIsInstance(get_lesson_factory('text'), TextLessonFactory)
        self.assertIsInstance(get_lesson_factory('file'), FileLessonFactory)
        with self.assertRaises(DomainError):
            get_lesson_factory('podcast')

    def test_each_factory_creates_its_own_product(self):
        media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media_root, ignore_errors=True)
        service = CourseService()
        with self.settings(MEDIA_ROOT=media_root):
            video = service.add_lesson(self.module, 'video', {'title': 'V', 'video_url': 'https://x.org/v.mp4'})
            text = service.add_lesson(self.module, 'text', {'title': 'T', 'body': 'Body'})
            file = service.add_lesson(self.module, 'file', {
                'title': 'F', 'file': SimpleUploadedFile('task.txt', b'task')})

        self.assertIsInstance(video, VideoLesson)
        self.assertIsInstance(text, TextLesson)
        self.assertIsInstance(file, FileLesson)
        self.assertEqual([video.order, text.order, file.order], [1, 2, 3])  # common algorithm
        self.assertEqual(Lesson.objects.get(pk=text.pk).lesson_type, 'text')

    def test_base_lesson_returns_content_of_concrete_type(self):
        CourseService().add_lesson(self.module, 'video', {'title': 'V', 'video_url': 'https://x.org/v.mp4'})
        base = Lesson.objects.get()  # loaded as the base class
        self.assertEqual(base.get_content(), {'type': 'video', 'video_url': 'https://x.org/v.mp4'})


class CompositeTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.student = make_user('student@test.local')
        self.course = make_course(self.teacher, modules=2, lessons_per_module=2)
        self.enrollment = Enrollment.objects.create(student=self.student, course=self.course)

    def test_tree_structure(self):
        module = self.course.get_children()[0]
        children = module.get_children()
        self.assertEqual(len(self.course.get_children()), 2)
        self.assertEqual(len(children), 3)  # 2 lessons + quiz
        self.assertIsInstance(children[-1], Quiz)
        self.assertEqual(children[0].get_children(), [])  # leaf

    def test_duration_is_summed_over_the_tree(self):
        # per module: 2 lessons * 10 min + quiz (1 question * 2 min) = 22
        self.assertEqual(self.course.get_duration(), 44)

    def test_progress_is_aggregated_over_the_tree(self):
        self.assertEqual(self.enrollment.calculate_progress(), 0)

        first_module = self.course.modules.first()
        for lesson in first_module.lessons.all():
            LessonProgress.objects.create(enrollment=self.enrollment, lesson=lesson)
        QuizAttempt.objects.create(quiz=first_module.quiz, student=self.student,
                                   status=QuizAttempt.Status.PASSED)
        # module 1 fully done (1.0), module 2 not started (0.0) -> 50 %
        self.assertEqual(self.enrollment.calculate_progress(), 50.0)

        one_lesson = self.course.modules.last().lessons.first()
        LessonProgress.objects.create(enrollment=self.enrollment, lesson=one_lesson)
        # module 2: 1 of 3 children -> (1 + 1/3) / 2
        self.assertAlmostEqual(self.enrollment.calculate_progress(), 66.7)


class ModerationTests(TestCase):
    def setUp(self):
        self.teacher = make_user('teacher@test.local', User.Role.TEACHER)
        self.course = make_course(self.teacher, modules=1, publish=False)
        self.service = CourseService()

    def test_review_and_approve(self):
        self.service.submit_for_review(self.course)
        self.assertEqual(self.course.status, Course.Status.ON_REVIEW)
        self.course.approve()
        self.assertEqual(self.course.status, Course.Status.PUBLISHED)
        self.assertIsNotNone(self.course.published_at)

    def test_rejected_course_can_be_edited_and_resubmitted(self):
        self.service.submit_for_review(self.course)
        self.course.reject('Too short')
        self.service.add_module(self.course, 'Extra module')
        self.service.submit_for_review(self.course)
        self.assertEqual(self.course.status, Course.Status.ON_REVIEW)

    def test_course_on_review_cannot_be_edited(self):
        self.service.submit_for_review(self.course)
        with self.assertRaises(DomainError):
            self.service.add_module(self.course, 'Late module')

    def test_only_teachers_create_courses(self):
        student = make_user('student@test.local')
        with self.assertRaises(DomainError):
            self.service.create_course(student, {'title': 'X'})
