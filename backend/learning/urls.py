from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import (
    LatestReviewsView, LessonViewSet, MyCertificatesView, MyEnrollmentViewSet, MyRecommendationsView,
    PlatformStatsView, QuizViewSet, TeacherAttemptViewSet, TeacherStatsView,
)

content = SimpleRouter()
content.register('lessons', LessonViewSet, basename='lesson')
content.register('quizzes', QuizViewSet, basename='quiz')
content.register('reviews/latest', LatestReviewsView, basename='latest-review')

me = SimpleRouter()
me.register('enrollments', MyEnrollmentViewSet, basename='my-enrollment')
me.register('certificates', MyCertificatesView, basename='my-certificate')

teacher = SimpleRouter()
teacher.register('attempts', TeacherAttemptViewSet, basename='teacher-attempt')

content_urls = [
    path('stats/', PlatformStatsView.as_view(), name='platform-stats'),
    *content.urls,
]
me_urls = [
    path('recommendations/', MyRecommendationsView.as_view(), name='my-recommendations'),
    path('', include(me.urls)),
]
teacher_urls = [
    path('stats/', TeacherStatsView.as_view(), name='teacher-stats'),
    path('', include(teacher.urls)),
]
