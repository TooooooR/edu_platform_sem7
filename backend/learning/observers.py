"""
GoF Observer — concrete observers.

Each observer has a single responsibility and reacts only to the events it
cares about. Order matters: ProgressObserver must run before
CertificateObserver, so it is subscribed first (see LearningConfig.ready).
"""

from django.core.mail import send_mail
from django.utils import timezone

from .events import EventType, LearningEvent, LearningEventPublisher, LearningObserver
from .models import Certificate, Enrollment

PROGRESS_EVENTS = {EventType.LESSON_COMPLETED, EventType.QUIZ_PASSED}


class ProgressObserver(LearningObserver):
    """Recalculates enrollment progress over the course tree (uses Composite)."""

    def update(self, event: LearningEvent) -> None:
        if event.type not in PROGRESS_EVENTS:
            return
        enrollment = event.enrollment
        enrollment.progress = enrollment.calculate_progress()
        enrollment.save(update_fields=['progress'])


class CertificateObserver(LearningObserver):
    """Issues a certificate when the course is 100% complete."""

    def __init__(self, publisher: LearningEventPublisher):
        # the observer itself announces the new certificate to other observers
        self.publisher = publisher

    def update(self, event: LearningEvent) -> None:
        if event.type not in PROGRESS_EVENTS:
            return
        enrollment = event.enrollment
        if enrollment.progress < 100 or Certificate.objects.filter(enrollment=enrollment).exists():
            return

        enrollment.status = Enrollment.Status.COMPLETED
        enrollment.completed_at = timezone.now()
        enrollment.save(update_fields=['status', 'completed_at'])
        certificate = Certificate.objects.create(
            enrollment=enrollment,
            number=f'EDU-{timezone.now():%Y}-{enrollment.pk:06d}')
        self.publisher.notify(LearningEvent(
            EventType.CERTIFICATE_ISSUED, enrollment, {'certificate_number': certificate.number}))


class NotificationObserver(LearningObserver):
    """Emails the student (in development the email is printed to the console)."""

    MESSAGES = {
        EventType.QUIZ_PASSED: ('Тест складено', 'Вітаємо! Ви успішно склали тест «{quiz}».'),
        EventType.QUIZ_FAILED: ('Тест не складено', 'Тест «{quiz}» не складено. Спробуйте ще раз.'),
        EventType.QUIZ_PENDING_REVIEW: ('Тест на перевірці',
                                        'Тест «{quiz}» надіслано викладачу на перевірку.'),
        EventType.CERTIFICATE_ISSUED: ('Сертифікат отримано',
                                       'Вітаємо із завершенням курсу «{course}»! '
                                       'Номер сертифіката: {certificate_number}.'),
    }

    def update(self, event: LearningEvent) -> None:
        if event.type not in self.MESSAGES:
            return
        subject, template = self.MESSAGES[event.type]
        context = {'course': event.enrollment.course.title, 'quiz': '', 'certificate_number': '',
                   **event.payload}
        send_mail(subject, template.format(**context), None, [event.enrollment.student.email],
                  fail_silently=True)
