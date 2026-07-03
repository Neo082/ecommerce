from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.db import transaction
from django.core.cache import cache

from orders.models import Order

LOCK_KEY = "auto_cancel_orders_lock"


@shared_task
def auto_cancel_pending_orders():

    if cache.get(LOCK_KEY):
        return "Already running"

    cache.set(LOCK_KEY, "1", timeout=300)

    try:
        timeout_time = timezone.now() - timedelta(minutes=30)

        orders = (
            Order.objects
            .filter(status='pending', created_at__lt=timeout_time)
            .prefetch_related('items__product')
        )

        count = orders.count()  # قبل از loop count بگیر

        with transaction.atomic():
            for order in orders:
                for item in order.items.all():
                    product = item.product
                    product.inventory += item.quantity
                    product.save(update_fields=['inventory'])

                order.change_status('cancelled')  # ✅ داخل loop

        return f"{count} orders cancelled"

    finally:
        cache.delete(LOCK_KEY)