from decimal import Decimal

from django.utils import timezone

from .models import Coupon, CouponUsage


class CouponValidationError(Exception):
    pass


def validate_coupon(coupon, order_amount, user=None):
    now = timezone.now()
    order_amount = Decimal(order_amount)

    if not coupon.is_active:
        raise CouponValidationError("Coupon is inactive.")

    if now < coupon.valid_from:
        raise CouponValidationError("Coupon is not active yet.")

    if now > coupon.valid_until:
        raise CouponValidationError("Coupon has expired.")

    if (
        coupon.usage_limit is not None
        and coupon.used_count >= coupon.usage_limit
    ):
        raise CouponValidationError(
            "Coupon usage limit has been reached."
        )

    if user is not None and CouponUsage.objects.filter(
        coupon=coupon,
        user=user,
    ).exists():
        raise CouponValidationError(
            "You have already used this coupon."
        )

    if order_amount < coupon.min_order_amount:
        raise CouponValidationError(
            "Order amount does not meet the minimum requirement."
        )

    if coupon.discount_type == Coupon.DISCOUNT_PERCENTAGE:
        discount = (
            order_amount
            * coupon.discount_value
            / Decimal("100")
        )
    else:
        discount = coupon.discount_value

    if coupon.max_discount_amount is not None:
        discount = min(
            discount,
            coupon.max_discount_amount,
        )

    discount = min(discount, order_amount)

    final_amount = order_amount - discount

    return {
        "coupon": coupon,
        "discount": discount,
        "final_amount": final_amount,
    }