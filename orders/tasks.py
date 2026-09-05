from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from products.models import Product
from orders.models import Order

import logging

logger = logging.getLogger(__name__)

LOCK_KEY = "auto_cancel_orders_lock"
ORDER_PAYMENT_TIMEOUT_MINUTES = 30


@shared_task
def auto_cancel_pending_orders():
    logger.info("Starting auto-cancel pending orders task")

    # cache.add is atomic with Redis/Memcached.
    # Only one task instance can acquire the lock.
    if not cache.add(LOCK_KEY, "1", timeout=300):
        logger.info(
            "Auto-cancel task skipped: another instance is already running"
        )
        return "Already running"

    try:
        timeout_time = (
            timezone.now()
            - timedelta(minutes=ORDER_PAYMENT_TIMEOUT_MINUTES)
        )

        order_ids = list(
            Order.objects
            .filter(
                status=Order.STATUS_PENDING,
                created_at__lt=timeout_time,
            )
            .values_list("id", flat=True)
        )

        logger.info(
            "Auto-cancel task found %d pending orders eligible for cancellation",
            len(order_ids),
        )

        cancelled_count = 0

        for order_id in order_ids:
            with transaction.atomic():
                order = (
                    Order.objects
                    .select_for_update()
                    .get(pk=order_id)
                )

                # Re-check after acquiring the lock.
                if order.status != Order.STATUS_PENDING:
                    logger.info(
                        "Order %s skipped: status changed before cancellation",
                        order_id,
                    )
                    continue

                items = list(
                    order.items
                    .values("product_id", "quantity")
                )

                product_ids = [
                    item["product_id"]
                    for item in items
                ]

                products = {
                    product.id: product
                    for product in (
                        Product.objects
                        .select_for_update()
                        .filter(id__in=product_ids)
                    )
                }

                for item in items:
                    product = products.get(item["product_id"])

                    if product is None:
                        raise RuntimeError(
                            f"Product {item['product_id']} "
                            f"for order {order.id} was not found."
                        )

                    product.inventory += item["quantity"]
                    product.save(
                        update_fields=["inventory"]
                    )

                order.change_status(Order.STATUS_CANCELLED)

                cancelled_count += 1

                logger.info(
                    "Order %s automatically cancelled and inventory restored",
                    order.id,
                )

        logger.info(
            "Auto-cancel pending orders completed: %d orders cancelled",
            cancelled_count,
        )

        return f"{cancelled_count} orders cancelled"

    except Exception:
        logger.exception(
            "Auto-cancel pending orders task failed"
        )
        raise

    finally:
        cache.delete(LOCK_KEY)