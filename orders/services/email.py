from django.conf import settings
from django.core.mail import send_mail


def send_order_email(order, subject, message):
    if not settings.ORDER_EMAIL_ENABLED:
        return

    send_mail(
        subject,
        message,
        settings.EMAIL_HOST_USER,
        [order.user.email],
        fail_silently=False,
    )
