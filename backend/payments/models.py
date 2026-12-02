from django.conf import settings
from django.db import models

from courses.models import Course


class Payment(models.Model):
    """Course payment. Payments are simulated: no real payment gateway is used."""

    class Status(models.TextChoices):
        SUCCESS = 'success', 'Успішно'
        FAILED = 'failed', 'Помилка'

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                related_name='payments', verbose_name='студент')
    course = models.ForeignKey(Course, on_delete=models.PROTECT,
                               related_name='payments', verbose_name='курс')
    amount = models.DecimalField('сума, грн', max_digits=8, decimal_places=2)
    status = models.CharField('статус', max_length=16, choices=Status.choices, default=Status.SUCCESS)
    transaction_id = models.CharField('ID транзакції', max_length=64, unique=True)
    created_at = models.DateTimeField('дата', auto_now_add=True)

    class Meta:
        verbose_name = 'оплата'
        verbose_name_plural = 'оплати'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.transaction_id}: {self.amount} грн'
