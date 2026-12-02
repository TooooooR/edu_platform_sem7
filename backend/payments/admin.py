from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Payments are created by the system only, so they are read-only in the admin."""

    list_display = ['transaction_id', 'student', 'course', 'amount', 'status', 'created_at']
    list_filter = ['status', 'course']
    search_fields = ['transaction_id', 'student__email', 'course__title']
    list_select_related = ['student', 'course']
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
