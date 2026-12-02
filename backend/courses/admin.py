from django.contrib import admin, messages

from .models import (
    AnswerOption, Category, Course, FileLesson, Lesson, Module, Question, Quiz, TextLesson, VideoLesson,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    prepopulated_fields = {'slug': ['name']}
    search_fields = ['name']


class ModuleInline(admin.TabularInline):
    model = Module
    extra = 0
    fields = ['order', 'title']
    show_change_link = True


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['title', 'teacher', 'category', 'level', 'price', 'status', 'created_at']
    list_filter = ['status', 'level', 'category']
    search_fields = ['title', 'description', 'teacher__email', 'teacher__last_name']
    list_select_related = ['teacher', 'category']
    readonly_fields = ['created_at', 'updated_at', 'published_at']
    inlines = [ModuleInline]
    actions = ['approve_courses', 'reject_courses']

    @admin.action(description='Схвалити та опублікувати вибрані курси')
    def approve_courses(self, request, queryset):
        approved = 0
        for course in queryset.filter(status=Course.Status.ON_REVIEW):
            course.approve()
            approved += 1
        self.message_user(request, f'Опубліковано курсів: {approved}', messages.SUCCESS)

    @admin.action(description='Відхилити вибрані курси')
    def reject_courses(self, request, queryset):
        rejected = 0
        for course in queryset.filter(status=Course.Status.ON_REVIEW):
            course.reject('Курс не відповідає вимогам платформи. Деталі — у листі від адміністратора.')
            rejected += 1
        self.message_user(request, f'Відхилено курсів: {rejected}', messages.WARNING)


class VideoLessonInline(admin.StackedInline):
    model = VideoLesson
    extra = 0
    fields = ['order', 'title', 'duration_min', 'video_url']


class TextLessonInline(admin.StackedInline):
    model = TextLesson
    extra = 0
    fields = ['order', 'title', 'duration_min', 'body']


class FileLessonInline(admin.StackedInline):
    model = FileLesson
    extra = 0
    fields = ['order', 'title', 'duration_min', 'file']


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ['title', 'course', 'order']
    list_filter = ['course']
    search_fields = ['title', 'course__title']
    inlines = [VideoLessonInline, TextLessonInline, FileLessonInline]


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    """Read-only overview of all lessons; lessons are edited inside their module."""

    list_display = ['title', 'module', 'lesson_type', 'order', 'duration_min']
    list_filter = ['lesson_type', 'module__course']
    search_fields = ['title', 'module__title']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 0
    fields = ['order', 'text', 'type', 'points']
    show_change_link = True


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ['title', 'module', 'grading_mode', 'pass_score']
    list_filter = ['grading_mode']
    search_fields = ['title', 'module__title', 'module__course__title']
    inlines = [QuestionInline]


class AnswerOptionInline(admin.TabularInline):
    model = AnswerOption
    extra = 0


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['text', 'quiz', 'type', 'points']
    list_filter = ['type']
    search_fields = ['text']
    inlines = [AnswerOptionInline]
