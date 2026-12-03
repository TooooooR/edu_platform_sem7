from rest_framework import serializers

from courses.models import Course, Lesson, Question, Quiz
from users.serializers import UserShortSerializer

from .models import Certificate, Enrollment, QuizAttempt, Review, StudentAnswer


class CourseShortSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source='category.name', read_only=True)
    teacher = UserShortSerializer(read_only=True)

    class Meta:
        model = Course
        fields = ['id', 'title', 'level', 'category', 'teacher']


class ReviewSerializer(serializers.ModelSerializer):
    student = UserShortSerializer(read_only=True)
    rating = serializers.IntegerField(min_value=1, max_value=5)

    class Meta:
        model = Review
        fields = ['id', 'student', 'rating', 'comment', 'created_at']
        read_only_fields = ['id', 'student', 'created_at']


class PublicReviewSerializer(ReviewSerializer):
    """Review with the course title (landing page)."""

    course = serializers.CharField(source='course.title', read_only=True)
    course_id = serializers.IntegerField(read_only=True)

    class Meta(ReviewSerializer.Meta):
        fields = ReviewSerializer.Meta.fields + ['course', 'course_id']


class PlatformStatsSerializer(serializers.Serializer):
    courses = serializers.IntegerField()
    teachers = serializers.IntegerField()
    students = serializers.IntegerField()
    certificates = serializers.IntegerField()
    avg_rating = serializers.FloatField(allow_null=True)


class EnrollmentSerializer(serializers.ModelSerializer):
    """Learning history row: course, status, progress, certificate."""

    course = CourseShortSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    certificate_number = serializers.SerializerMethodField()

    class Meta:
        model = Enrollment
        fields = ['id', 'course', 'status', 'status_display', 'progress', 'enrolled_at', 'completed_at',
                  'certificate_number']

    def get_certificate_number(self, enrollment) -> str | None:
        certificate = getattr(enrollment, 'certificate', None)
        return certificate.number if certificate else None


class EnrollmentDetailSerializer(EnrollmentSerializer):
    """Course tree with the student's progress on every node (built with the Composite)."""

    modules = serializers.SerializerMethodField()

    class Meta(EnrollmentSerializer.Meta):
        fields = EnrollmentSerializer.Meta.fields + ['modules']

    def get_modules(self, enrollment) -> list[dict]:
        modules = []
        for module in enrollment.course.get_children():
            quiz = getattr(module, 'quiz', None)
            modules.append({
                'id': module.pk,
                'title': module.title,
                'order': module.order,
                'progress': round(module.get_progress(enrollment) * 100, 1),
                'lessons': [{
                    'id': lesson.pk,
                    'title': lesson.title,
                    'lesson_type': lesson.lesson_type,
                    'duration_min': lesson.duration_min,
                    'completed': lesson.get_progress(enrollment) == 1.0,
                } for lesson in module.lessons.all()],
                'quiz': {
                    'id': quiz.pk,
                    'title': quiz.title,
                    'passed': quiz.get_progress(enrollment) == 1.0,
                } if quiz else None,
            })
        return modules


class CertificateSerializer(serializers.ModelSerializer):
    course = serializers.CharField(source='enrollment.course.title', read_only=True)
    student = serializers.CharField(source='enrollment.student.get_full_name', read_only=True)
    teacher = serializers.CharField(source='enrollment.course.teacher.get_full_name', read_only=True)

    class Meta:
        model = Certificate
        fields = ['number', 'course', 'student', 'teacher', 'issued_at']


# ---------------------------------------------------------------------------
# Lessons and quizzes (student side)
# ---------------------------------------------------------------------------
class LessonDetailSerializer(serializers.ModelSerializer):
    module = serializers.CharField(source='module.title', read_only=True)
    course_id = serializers.IntegerField(source='module.course_id', read_only=True)
    content = serializers.SerializerMethodField()
    completed = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ['id', 'title', 'lesson_type', 'duration_min', 'order', 'module', 'course_id',
                  'content', 'completed']

    def get_content(self, lesson) -> dict:
        content = lesson.get_content()
        request = self.context.get('request')
        if content.get('file_url') and request:
            content['file_url'] = request.build_absolute_uri(content['file_url'])
        return content

    def get_completed(self, lesson) -> bool:
        enrollment = self.context.get('enrollment')
        return bool(enrollment) and lesson.get_progress(enrollment) == 1.0


class StudentQuestionSerializer(serializers.ModelSerializer):
    """Question without correct answers."""

    options = serializers.SerializerMethodField()

    class Meta:
        model = Question
        fields = ['id', 'text', 'type', 'points', 'order', 'options']

    def get_options(self, question) -> list[dict]:
        return [{'id': option.pk, 'text': option.text} for option in question.options.all()]


class AttemptShortSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    percent = serializers.FloatField(read_only=True)

    class Meta:
        model = QuizAttempt
        fields = ['id', 'status', 'status_display', 'score', 'max_score', 'percent', 'submitted_at',
                  'reviewed_at']


class StudentQuizSerializer(serializers.ModelSerializer):
    module = serializers.CharField(source='module.title', read_only=True)
    course_id = serializers.IntegerField(source='module.course_id', read_only=True)
    questions = StudentQuestionSerializer(many=True, read_only=True)
    attempts = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = ['id', 'title', 'module', 'course_id', 'pass_score', 'grading_mode', 'questions', 'attempts']

    def get_attempts(self, quiz) -> list[dict]:
        user = self.context['request'].user
        return AttemptShortSerializer(quiz.attempts.filter(student=user), many=True).data


class AnswerInputSerializer(serializers.Serializer):
    question = serializers.IntegerField()
    options = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)
    text = serializers.CharField(required=False, allow_blank=True, default='')


class QuizSubmitSerializer(serializers.Serializer):
    answers = AnswerInputSerializer(many=True)

    def to_service_format(self) -> dict:
        return {a['question']: {'options': a['options'], 'text': a['text']}
                for a in self.validated_data['answers']}


class StudentAnswerSerializer(serializers.ModelSerializer):
    question = serializers.CharField(source='question.text', read_only=True)
    question_id = serializers.IntegerField(read_only=True)
    question_type = serializers.CharField(source='question.type', read_only=True)
    max_points = serializers.IntegerField(source='question.points', read_only=True)
    selected_options = serializers.SerializerMethodField()
    correct_options = serializers.SerializerMethodField()

    class Meta:
        model = StudentAnswer
        fields = ['question_id', 'question', 'question_type', 'selected_options', 'correct_options',
                  'text_answer', 'awarded_points', 'max_points']

    def get_selected_options(self, answer) -> list[str]:
        return [option.text for option in answer.selected_options.all()]

    def get_correct_options(self, answer) -> list[str]:
        return [option.text for option in answer.question.options.all() if option.is_correct]


class AttemptDetailSerializer(AttemptShortSerializer):
    quiz = serializers.CharField(source='quiz.title', read_only=True)
    quiz_id = serializers.IntegerField(read_only=True)
    course = serializers.CharField(source='quiz.module.course.title', read_only=True)
    student = UserShortSerializer(read_only=True)
    answers = StudentAnswerSerializer(many=True, read_only=True)

    class Meta(AttemptShortSerializer.Meta):
        fields = AttemptShortSerializer.Meta.fields + ['quiz', 'quiz_id', 'course', 'student', 'answers']


class ReviewAttemptSerializer(serializers.Serializer):
    points = serializers.DictField(child=serializers.IntegerField(min_value=0),
                                   help_text='{question_id: points} for the open questions')
