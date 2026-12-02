from django.db.models import Avg, Count, Prefetch
from django_filters import rest_framework as filters
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import ListAPIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from common.api import IsStudent, IsTeacher
from learning.serializers import EnrollmentSerializer, ReviewSerializer
from learning.services import EnrollmentService, LearningService
from users.models import User
from users.serializers import UserShortSerializer

from .models import Category, Course, Lesson, Module, Quiz
from .serializers import (
    CategorySerializer, CourseDetailSerializer, CourseListSerializer, TeacherCourseSerializer,
    TeacherLessonSerializer, TeacherModuleSerializer, TeacherQuizSerializer,
)
from .services import CourseService


# ---------------------------------------------------------------------------
# Public catalog
# ---------------------------------------------------------------------------
class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None
    permission_classes = [permissions.AllowAny]


class TeacherListView(ListAPIView):
    """Teachers that have published courses (for the "search by teacher" filter)."""

    serializer_class = UserShortSerializer
    pagination_class = None
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return (User.objects.filter(role=User.Role.TEACHER,
                                    taught_courses__status=Course.Status.PUBLISHED)
                .distinct().order_by('last_name'))


class CourseFilter(filters.FilterSet):
    category = filters.CharFilter(field_name='category__slug')
    level = filters.ChoiceFilter(choices=Course.Level.choices)
    teacher = filters.NumberFilter(field_name='teacher_id')
    min_price = filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = filters.NumberFilter(field_name='price', lookup_expr='lte')

    class Meta:
        model = Course
        fields = ['category', 'level', 'teacher', 'min_price', 'max_price']


class CourseViewSet(viewsets.ReadOnlyModelViewSet):
    """Catalog of published courses: filters, search, course programme, enrollment, reviews."""

    permission_classes = [permissions.AllowAny]
    filterset_class = CourseFilter
    search_fields = ['title', 'description', 'teacher__first_name', 'teacher__last_name']
    ordering_fields = ['price', 'published_at', 'students_count', 'avg_rating']
    ordering = ['-published_at']

    def get_queryset(self):
        queryset = (Course.objects.filter(status=Course.Status.PUBLISHED)
                    .select_related('category', 'teacher')
                    .annotate(students_count=Count('enrollments', distinct=True),
                              avg_rating=Avg('reviews__rating')))
        if self.action == 'retrieve':
            queryset = queryset.prefetch_related(
                Prefetch('modules', queryset=Module.objects.prefetch_related('lessons', 'quiz__questions')))
        return queryset

    def get_serializer_class(self):
        return CourseDetailSerializer if self.action == 'retrieve' else CourseListSerializer

    @extend_schema(request=None, responses={201: EnrollmentSerializer})
    @action(detail=True, methods=['post'], permission_classes=[IsStudent])
    def enroll(self, request, pk=None):
        """Enroll in the course (the payment is simulated)."""
        enrollment = EnrollmentService().enroll(request.user, self.get_object())
        return Response(EnrollmentSerializer(enrollment).data, status=status.HTTP_201_CREATED)

    @extend_schema(methods=['get'], responses=ReviewSerializer(many=True))
    @extend_schema(methods=['post'], request=ReviewSerializer, responses={201: ReviewSerializer})
    @action(detail=True, methods=['get', 'post'], pagination_class=None)
    def reviews(self, request, pk=None):
        course = self.get_object()
        if request.method == 'GET':
            reviews = course.reviews.select_related('student')
            return Response(ReviewSerializer(reviews, many=True).data)

        if not IsStudent().has_permission(request, self):
            self.permission_denied(request, message=IsStudent.message)
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = LearningService().rate_course(request.user, course, **serializer.validated_data)
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Teacher cabinet: courses, modules, lessons, quizzes of the current teacher
# ---------------------------------------------------------------------------
class TeacherCourseViewSet(viewsets.ModelViewSet):
    serializer_class = TeacherCourseSerializer
    permission_classes = [IsTeacher]
    pagination_class = None
    service = CourseService()

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return Course.objects.none()
        return (Course.objects.filter(teacher=self.request.user)
                .select_related('category')
                .prefetch_related('modules__lessons', 'modules__quiz__questions'))

    def perform_create(self, serializer):
        serializer.instance = self.service.create_course(self.request.user, serializer.validated_data)

    def perform_update(self, serializer):
        self.service.ensure_editable(serializer.instance)
        serializer.save()

    def perform_destroy(self, instance):
        self.service.delete_course(instance)

    @extend_schema(request=None, responses=TeacherCourseSerializer)
    @action(detail=True, methods=['post'], url_path='submit-review')
    def submit_review(self, request, pk=None):
        """Send the course to the administrator for moderation."""
        course = self.get_object()
        self.service.submit_for_review(course)
        return Response(self.get_serializer(course).data)


class TeacherModuleViewSet(viewsets.ModelViewSet):
    serializer_class = TeacherModuleSerializer
    permission_classes = [IsTeacher]
    pagination_class = None
    service = CourseService()

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return Module.objects.none()
        return Module.objects.filter(course__teacher=self.request.user)

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = self.service.add_module(data['course'], data['title'],
                                                      data.get('description', ''))

    def perform_update(self, serializer):
        self.service.ensure_editable(serializer.instance.course)
        serializer.save()

    def perform_destroy(self, instance):
        self.service.ensure_editable(instance.course)
        instance.delete()


class TeacherLessonViewSet(viewsets.ModelViewSet):
    serializer_class = TeacherLessonSerializer
    permission_classes = [IsTeacher]
    pagination_class = None
    parser_classes = [JSONParser, MultiPartParser, FormParser]  # multipart for file lessons
    service = CourseService()

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return Lesson.objects.none()
        queryset = Lesson.objects.filter(module__course__teacher=self.request.user)
        module = self.request.query_params.get('module')
        return queryset.filter(module_id=module) if module else queryset

    def perform_create(self, serializer):
        data = dict(serializer.validated_data)
        module, lesson_type = data.pop('module'), data.pop('lesson_type')
        # Factory Method: CourseService picks the factory by lesson type
        serializer.instance = self.service.add_lesson(module, lesson_type, data)

    def perform_update(self, serializer):
        data = dict(serializer.validated_data)
        data.pop('module', None)
        data.pop('lesson_type', None)
        serializer.instance = self.service.update_lesson(serializer.instance, data)

    def perform_destroy(self, instance):
        self.service.ensure_editable(instance.module.course)
        instance.delete()


class TeacherQuizViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, mixins.ListModelMixin,
                         mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """Quizzes are created with all questions at once; to change one, delete and create it again."""

    serializer_class = TeacherQuizSerializer
    permission_classes = [IsTeacher]
    pagination_class = None
    service = CourseService()

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return Quiz.objects.none()
        return (Quiz.objects.filter(module__course__teacher=self.request.user)
                .prefetch_related('questions__options'))

    def perform_create(self, serializer):
        data = serializer.validated_data
        serializer.instance = self.service.add_quiz(
            data['module'], data['title'], data['questions'],
            pass_score=data.get('pass_score', 60), grading_mode=data.get('grading_mode', 'auto'))

    def perform_destroy(self, instance):
        self.service.ensure_editable(instance.module.course)
        instance.delete()
