from django.urls import path

from .views import ReportDetailView, ReportListView

urlpatterns = [
    path('', ReportListView.as_view(), name='report-list'),
    path('<slug:report_type>/', ReportDetailView.as_view(), name='report-detail'),
]
