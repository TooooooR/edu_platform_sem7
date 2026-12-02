"""Entry point for reports: picks a generator by report type (used by the API)."""

from datetime import date

from common.exceptions import DomainError

from .generators import (
    CoursePopularityReport, Report, ReportGenerator, RevenueReport, StudentPerformanceReport,
    TeacherRatingReport,
)


class ReportService:
    generators: dict[str, type[ReportGenerator]] = {
        'popularity': CoursePopularityReport,
        'teachers': TeacherRatingReport,
        'revenue': RevenueReport,
        'performance': StudentPerformanceReport,
    }

    def get_report(self, report_type: str, date_from: date | None = None,
                   date_to: date | None = None, **options) -> Report:
        try:
            generator_class = self.generators[report_type]
        except KeyError:
            raise DomainError(f'Невідомий тип звіту: {report_type}') from None
        return generator_class(**options).generate(date_from, date_to)
