from django.urls import include, path
from rest_framework.routers import DefaultRouter, SimpleRouter

from .views import (
    CategoryViewSet, CourseViewSet, TeacherCourseViewSet, TeacherLessonViewSet, TeacherListView,
    TeacherModuleViewSet, TeacherQuizViewSet,
)

catalog = DefaultRouter()
catalog.register('categories', CategoryViewSet, basename='category')
catalog.register('courses', CourseViewSet, basename='course')

teacher = SimpleRouter()
teacher.register('courses', TeacherCourseViewSet, basename='teacher-course')
teacher.register('modules', TeacherModuleViewSet, basename='teacher-module')
teacher.register('lessons', TeacherLessonViewSet, basename='teacher-lesson')
teacher.register('quizzes', TeacherQuizViewSet, basename='teacher-quiz')

catalog_urls = [
    path('teachers/', TeacherListView.as_view(), name='teacher-list'),
    path('', include(catalog.urls)),
]
teacher_urls = teacher.urls
