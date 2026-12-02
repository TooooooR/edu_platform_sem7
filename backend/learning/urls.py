from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import (
    LessonViewSet, MyCertificatesView, MyEnrollmentViewSet, MyRecommendationsView, QuizViewSet,
    TeacherAttemptViewSet, TeacherStatsView,
)

content = SimpleRouter()
content.register('lessons', LessonViewSet, basename='lesson')
content.register('quizzes', QuizViewSet, basename='quiz')

me = SimpleRouter()
me.register('enrollments', MyEnrollmentViewSet, basename='my-enrollment')
me.register('certificates', MyCertificatesView, basename='my-certificate')

teacher = SimpleRouter()
teacher.register('attempts', TeacherAttemptViewSet, basename='teacher-attempt')

content_urls = content.urls
me_urls = [
    path('recommendations/', MyRecommendationsView.as_view(), name='my-recommendations'),
    path('', include(me.urls)),
]
teacher_urls = [
    path('stats/', TeacherStatsView.as_view(), name='teacher-stats'),
    path('', include(teacher.urls)),
]
