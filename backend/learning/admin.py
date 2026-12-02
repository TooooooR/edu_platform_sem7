from django.contrib import admin

from .models import Certificate, Enrollment, LessonProgress, QuizAttempt, Review, StudentAnswer


class LessonProgressInline(admin.TabularInline):
    model = LessonProgress
    extra = 0
    readonly_fields = ['lesson', 'completed_at']
    can_delete = False


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ['student', 'course', 'status', 'progress', 'enrolled_at', 'completed_at']
    list_filter = ['status', 'course']
    search_fields = ['student__email', 'student__last_name', 'course__title']
    list_select_related = ['student', 'course']
    readonly_fields = ['enrolled_at']
    inlines = [LessonProgressInline]


class StudentAnswerInline(admin.TabularInline):
    model = StudentAnswer
    extra = 0
    fields = ['question', 'selected_options', 'text_answer', 'awarded_points']
    readonly_fields = ['question', 'selected_options', 'text_answer']
    can_delete = False


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ['student', 'quiz', 'score', 'max_score', 'status', 'submitted_at', 'reviewed_by']
    list_filter = ['status', 'quiz__grading_mode']
    search_fields = ['student__email', 'quiz__title']
    list_select_related = ['student', 'quiz', 'reviewed_by']
    readonly_fields = ['submitted_at']
    inlines = [StudentAnswerInline]


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ['number', 'enrollment', 'issued_at']
    search_fields = ['number', 'enrollment__student__email', 'enrollment__course__title']
    readonly_fields = ['issued_at']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['course', 'student', 'rating', 'created_at']
    list_filter = ['rating', 'course']
    search_fields = ['course__title', 'student__email', 'comment']
