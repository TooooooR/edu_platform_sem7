from decimal import Decimal

from rest_framework import serializers


class ReportQuerySerializer(serializers.Serializer):
    """Optional report period: ?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD"""

    date_from = serializers.DateField(required=False, default=None)
    date_to = serializers.DateField(required=False, default=None)

    def validate(self, attrs):
        if attrs['date_from'] and attrs['date_to'] and attrs['date_from'] > attrs['date_to']:
            raise serializers.ValidationError('date_from не може бути пізніше за date_to')
        return attrs


class ReportSerializer(serializers.Serializer):
    title = serializers.CharField()
    columns = serializers.ListField(child=serializers.CharField())
    rows = serializers.SerializerMethodField()
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    generated_at = serializers.DateTimeField()

    def get_rows(self, report) -> list[list]:
        # Decimal is not JSON-friendly for charts on the frontend
        return [[float(value) if isinstance(value, Decimal) else value for value in row]
                for row in report.rows]
