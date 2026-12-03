from django.db.models import Avg, Count
from rest_framework import serializers

from users.serializers import UserShortSerializer

from .models import AnswerOption, Category, Course, Lesson, Module, Question, Quiz


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']


class PublicTeacherSerializer(serializers.Serializer):
    """Teacher card for the catalog filter and the landing page."""

    id = serializers.IntegerField()
    full_name = serializers.CharField(source='get_full_name')
    courses_count = serializers.SerializerMethodField()
    students_count = serializers.SerializerMethodField()
    avg_rating = serializers.SerializerMethodField()
    categories = serializers.SerializerMethodField()

    @staticmethod
    def _published(teacher):
        return teacher.taught_courses.filter(status=Course.Status.PUBLISHED)

    def get_courses_count(self, teacher) -> int:
        return self._published(teacher).count()

    def get_students_count(self, teacher) -> int:
        return self._published(teacher).aggregate(n=Count('enrollments'))['n']

    def get_avg_rating(self, teacher) -> float | None:
        value = self._published(teacher).aggregate(avg=Avg('reviews__rating'))['avg']
        return round(value, 1) if value is not None else None

    def get_categories(self, teacher) -> list[str]:
        return sorted(set(self._published(teacher).values_list('category__name', flat=True)))


# ---------------------------------------------------------------------------
# Public catalog
# ---------------------------------------------------------------------------
class CourseListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    teacher = UserShortSerializer(read_only=True)
    level_display = serializers.CharField(source='get_level_display', read_only=True)
    students_count = serializers.IntegerField(read_only=True)
    avg_rating = serializers.FloatField(read_only=True)

    class Meta:
        model = Course
        fields = ['id', 'title', 'description', 'level', 'level_display', 'price', 'category',
                  'teacher', 'students_count', 'avg_rating', 'published_at']


class LessonOutlineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = ['id', 'title', 'lesson_type', 'duration_min', 'order']


class QuizOutlineSerializer(serializers.ModelSerializer):
    questions_count = serializers.IntegerField(source='questions.count', read_only=True)

    class Meta:
        model = Quiz
        fields = ['id', 'title', 'pass_score', 'grading_mode', 'questions_count']


class ModuleOutlineSerializer(serializers.ModelSerializer):
    lessons = LessonOutlineSerializer(many=True, read_only=True)
    quiz = serializers.SerializerMethodField()

    class Meta:
        model = Module
        fields = ['id', 'title', 'description', 'order', 'lessons', 'quiz']

    def get_quiz(self, module) -> dict | None:
        quiz = getattr(module, 'quiz', None)
        return QuizOutlineSerializer(quiz).data if quiz else None


class CourseDetailSerializer(CourseListSerializer):
    """Course page with the full programme (preview for guests)."""

    modules = ModuleOutlineSerializer(many=True, read_only=True)
    duration_min = serializers.IntegerField(source='get_duration', read_only=True)
    reviews_count = serializers.IntegerField(source='reviews.count', read_only=True)
    is_enrolled = serializers.SerializerMethodField()

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ['modules', 'duration_min', 'reviews_count', 'is_enrolled']

    def get_is_enrolled(self, course) -> bool:
        user = self.context['request'].user
        return user.is_authenticated and course.enrollments.filter(student=user).exists()


# ---------------------------------------------------------------------------
# Teacher cabinet
# ---------------------------------------------------------------------------
class TeacherCourseSerializer(serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())
    category_name = serializers.CharField(source='category.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    students_count = serializers.IntegerField(source='enrollments.count', read_only=True)
    modules = ModuleOutlineSerializer(many=True, read_only=True)

    class Meta:
        model = Course
        fields = ['id', 'title', 'description', 'level', 'price', 'category', 'category_name', 'status',
                  'status_display', 'rejection_reason', 'students_count', 'created_at', 'published_at',
                  'modules']
        read_only_fields = ['status', 'rejection_reason', 'created_at', 'published_at']


class TeacherModuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Module
        fields = ['id', 'course', 'title', 'description', 'order']
        read_only_fields = ['order']

    def validate_course(self, course):
        if course.teacher_id != self.context['request'].user.pk:
            raise serializers.ValidationError('Це не ваш курс')
        if self.instance and self.instance.course_id != course.pk:
            raise serializers.ValidationError('Модуль не можна перенести в інший курс')
        return course


class TeacherLessonSerializer(serializers.Serializer):
    """One serializer for all lesson types; type-specific fields are optional and
    checked against `lesson_type` (the lesson itself is created by a LessonFactory)."""

    TYPE_FIELDS = {'video': 'video_url', 'text': 'body', 'file': 'file'}

    id = serializers.IntegerField(read_only=True)
    module = serializers.PrimaryKeyRelatedField(queryset=Module.objects.all())
    lesson_type = serializers.ChoiceField(choices=Lesson.LessonType.choices)
    title = serializers.CharField(max_length=200)
    duration_min = serializers.IntegerField(min_value=1, default=10)
    order = serializers.IntegerField(min_value=1, required=False)
    video_url = serializers.URLField(required=False)
    body = serializers.CharField(required=False)
    file = serializers.FileField(required=False, write_only=True)
    content = serializers.SerializerMethodField()

    def get_content(self, lesson) -> dict:
        return lesson.get_content()

    def validate_module(self, module):
        if module.course.teacher_id != self.context['request'].user.pk:
            raise serializers.ValidationError('Це не ваш модуль')
        return module

    def validate(self, attrs):
        if self.instance is None:  # creation: the type-specific field is required
            field = self.TYPE_FIELDS[attrs['lesson_type']]
            if not attrs.get(field):
                raise serializers.ValidationError({field: 'Обов\'язкове поле для цього типу уроку'})
        elif 'lesson_type' in attrs and attrs['lesson_type'] != self.instance.lesson_type:
            raise serializers.ValidationError({'lesson_type': 'Тип уроку не можна змінити'})
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance.as_concrete())
        data['module'] = instance.module_id
        return data


class AnswerOptionWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnswerOption
        fields = ['id', 'text', 'is_correct']
        read_only_fields = ['id']


class QuestionWriteSerializer(serializers.ModelSerializer):
    options = AnswerOptionWriteSerializer(many=True, required=False)

    class Meta:
        model = Question
        fields = ['id', 'text', 'type', 'points', 'order', 'options']
        read_only_fields = ['id', 'order']

    def validate(self, attrs):
        options = attrs.get('options', [])
        if attrs.get('type') == Question.QuestionType.OPEN:
            if options:
                raise serializers.ValidationError('Відкрите питання не має варіантів відповіді')
        elif not any(option.get('is_correct') for option in options):
            raise serializers.ValidationError('Позначте хоча б один правильний варіант')
        return attrs


class TeacherQuizSerializer(serializers.ModelSerializer):
    """Quiz with questions and correct answers (teacher view). Created with nested questions."""

    questions = QuestionWriteSerializer(many=True)

    class Meta:
        model = Quiz
        fields = ['id', 'module', 'title', 'pass_score', 'grading_mode', 'questions']

    def validate_module(self, module):
        if module.course.teacher_id != self.context['request'].user.pk:
            raise serializers.ValidationError('Це не ваш модуль')
        return module

    def validate_questions(self, questions):
        if not questions:
            raise serializers.ValidationError('Додайте хоча б одне питання')
        return questions
