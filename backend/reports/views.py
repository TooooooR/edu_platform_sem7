from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import IsPlatformAdmin

from .serializers import ReportQuerySerializer, ReportSerializer
from .services import ReportService

REPORT_TITLES = {
    'popularity': 'Популярність курсів',
    'teachers': 'Рейтинг викладачів',
    'revenue': 'Фінансові показники',
    'performance': 'Успішність студентів',
}


class ReportListView(APIView):
    permission_classes = [IsPlatformAdmin]

    @extend_schema(operation_id='reports_list', responses={200: dict})
    def get(self, request):
        """Available report types."""
        return Response([{'type': key, 'title': REPORT_TITLES.get(key, key)}
                         for key in ReportService.generators])


class ReportDetailView(APIView):
    permission_classes = [IsPlatformAdmin]

    @extend_schema(parameters=[OpenApiParameter('date_from', str), OpenApiParameter('date_to', str)],
                   responses=ReportSerializer)
    def get(self, request, report_type):
        """Build a report (Template Method) for an optional period."""
        period = ReportQuerySerializer(data=request.query_params)
        period.is_valid(raise_exception=True)
        report = ReportService().get_report(report_type, **period.validated_data)
        return Response(ReportSerializer(report).data)
