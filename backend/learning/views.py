from django.db.models import Avg, Prefetch
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import IsStudent, IsTeacher
from courses.models import Course, Lesson, Quiz
from courses.serializers import CourseListSerializer
from reports.serializers import ReportQuerySerializer, ReportSerializer
from reports.services import ReportService

from users.models import User

from .models import Certificate, Enrollment, QuizAttempt, Review
from .serializers import (
    AttemptDetailSerializer, CertificateSerializer, EnrollmentDetailSerializer, EnrollmentSerializer,
    LessonDetailSerializer, PlatformStatsSerializer, PublicReviewSerializer, QuizSubmitSerializer,
    ReviewAttemptSerializer, StudentQuizSerializer,
)
from .services import LearningService, RecommendationService, get_enrollment


def check_content_access(user, course: Course):
    """Lessons and quizzes: enrolled students, the course teacher and admins.
    Returns the student's enrollment (or None for the teacher / admin)."""
    if course.teacher_id == user.pk or user.is_admin or user.is_staff:
        return None
    return get_enrollment(user, course)  # raises AccessDenied when not enrolled


# ---------------------------------------------------------------------------
# Public data for the landing page
# ---------------------------------------------------------------------------
class PlatformStatsView(APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses=PlatformStatsSerializer)
    def get(self, request):
        published = Course.objects.filter(status=Course.Status.PUBLISHED)
        avg = Review.objects.aggregate(avg=Avg('rating'))['avg']
        return Response(PlatformStatsSerializer({
            'courses': published.count(),
            'teachers': published.values('teacher').distinct().count(),
            'students': User.objects.filter(role=User.Role.STUDENT).count(),
            'certificates': Certificate.objects.count(),
            'avg_rating': round(avg, 1) if avg is not None else None,
        }).data)


class LatestReviewsView(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Landing page: the 6 newest positive reviews (rating 4+) with a comment."""

    permission_classes = [permissions.AllowAny]
    serializer_class = PublicReviewSerializer
    pagination_class = None
    filter_backends = []
    queryset = (Review.objects.exclude(comment='')
                .filter(rating__gte=4, course__status=Course.Status.PUBLISHED)
                .select_related('student', 'course')[:6])


# ---------------------------------------------------------------------------
# Lessons and quizzes
# ---------------------------------------------------------------------------
class LessonViewSet(viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated]
    queryset = Lesson.objects.select_related('module__course')
    serializer_class = LessonDetailSerializer

    def retrieve(self, request, pk=None):
        lesson = self.get_object()
        enrollment = check_content_access(request.user, lesson.module.course)
        serializer = self.get_serializer(lesson.as_concrete(),
                                         context={'request': request, 'enrollment': enrollment})
        return Response(serializer.data)

    @extend_schema(request=None, responses=EnrollmentSerializer)
    @action(detail=True, methods=['post'], permission_classes=[IsStudent])
    def complete(self, request, pk=None):
        """Mark the lesson as completed (publishes LESSON_COMPLETED -> observers update progress)."""
        enrollment = LearningService().complete_lesson(request.user, self.get_object())
        enrollment.refresh_from_db()
        return Response(EnrollmentSerializer(enrollment).data)


class QuizViewSet(viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated]
    queryset = Quiz.objects.select_related('module__course').prefetch_related('questions__options')
    serializer_class = StudentQuizSerializer

    def retrieve(self, request, pk=None):
        quiz = self.get_object()
        check_content_access(request.user, quiz.module.course)
        return Response(self.get_serializer(quiz).data)

    @extend_schema(request=QuizSubmitSerializer, responses={201: AttemptDetailSerializer})
    @action(detail=True, methods=['post'], permission_classes=[IsStudent])
    def submit(self, request, pk=None):
        """Submit answers; the quiz grades them with its strategy (auto / manual)."""
        serializer = QuizSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attempt = LearningService().submit_quiz(request.user, self.get_object(),
                                                serializer.to_service_format())
        return Response(AttemptDetailSerializer(attempt).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Student cabinet (/api/me/...)
# ---------------------------------------------------------------------------
class MyEnrollmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Learning history. Detail is looked up by course id: /api/me/enrollments/<course_id>/"""

    permission_classes = [IsStudent]
    pagination_class = None
    lookup_field = 'course'
    lookup_url_kwarg = 'course_id'

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return Enrollment.objects.none()
        return (Enrollment.objects.filter(student=self.request.user)
                .select_related('course__category', 'course__teacher', 'certificate'))

    def get_serializer_class(self):
        return EnrollmentDetailSerializer if self.action == 'retrieve' else EnrollmentSerializer


class MyCertificatesView(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStudent]
    serializer_class = CertificateSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return Certificate.objects.none()
        return (Certificate.objects.filter(enrollment__student=self.request.user)
                .select_related('enrollment__course__teacher', 'enrollment__student'))


class MyRecommendationsView(APIView):
    permission_classes = [IsStudent]

    @extend_schema(responses=CourseListSerializer(many=True))
    def get(self, request):
        courses = RecommendationService().recommend_for(request.user)
        for course in courses:
            course.students_count = course.popularity
        return Response(CourseListSerializer(courses, many=True).data)


# ---------------------------------------------------------------------------
# Teacher: checking quiz attempts and statistics
# ---------------------------------------------------------------------------
class TeacherAttemptViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsTeacher]
    serializer_class = AttemptDetailSerializer
    filterset_fields = ['status', 'quiz']

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # schema generation, no user
            return QuizAttempt.objects.none()
        return (QuizAttempt.objects.filter(quiz__module__course__teacher=self.request.user)
                .select_related('quiz__module__course', 'student')
                .prefetch_related('answers__selected_options',
                                  Prefetch('answers__question__options')))

    @extend_schema(request=ReviewAttemptSerializer, responses=AttemptDetailSerializer)
    @action(detail=True, methods=['post'])
    def review(self, request, pk=None):
        """Grade the open questions of an attempt waiting for review."""
        serializer = ReviewAttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attempt = LearningService().review_attempt(request.user, self.get_object(),
                                                   serializer.validated_data['points'])
        return Response(self.get_serializer(self.get_queryset().get(pk=attempt.pk)).data)


class TeacherStatsView(APIView):
    permission_classes = [IsTeacher]

    @extend_schema(parameters=[OpenApiParameter('date_from', str), OpenApiParameter('date_to', str)],
                   responses=ReportSerializer)
    def get(self, request):
        """Student performance on the teacher's courses (Template Method report)."""
        period = ReportQuerySerializer(data=request.query_params)
        period.is_valid(raise_exception=True)
        report = ReportService().get_report('performance', **period.validated_data, teacher=request.user)
        return Response(ReportSerializer(report).data)
