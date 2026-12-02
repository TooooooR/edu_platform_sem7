"""Simulated payments: no real payment gateway is called."""

import uuid

from .models import Payment


class PaymentService:
    def process_payment(self, student, course) -> Payment:
        return Payment.objects.create(
            student=student,
            course=course,
            amount=course.price,
            status=Payment.Status.SUCCESS,
            transaction_id=f'SIM-{uuid.uuid4().hex[:16].upper()}',
        )
