import logging

from django.db import transaction

from coupons.models import Coupon, CouponUsage
from products.models import Product

from .exceptions import PaymentError
from .gateway import PaymentGateway
from ..models import Order

logger = logging.getLogger("payment")


class PaymentService:

    def __init__(self, gateway: PaymentGateway):
        self.gateway = gateway

    def request_payment(self, payment):
        with transaction.atomic():
            payment = (
                payment.__class__
                .objects
                .select_for_update()
                .select_related("order")
                .get(pk=payment.pk)
            )

            # Final consistency check under lock.
            if payment.order.status != "pending":
                raise PaymentError(
                    "Payment can only be started for a pending order."
                )

            if payment.status == "success":
                raise PaymentError(
                    "Order has already been paid."
                )

            logger.info(
                "Starting payment | payment_id=%s order_id=%s amount=%s",
                payment.id,
                payment.order_id,
                payment.amount,
            )

            result = self.gateway.request_payment(payment)

            if not result.get("success"):
                logger.warning(
                    "Payment request failed | payment_id=%s order_id=%s "
                    "code=%s message=%s",
                    payment.id,
                    payment.order_id,
                    result.get("code"),
                    result.get("message"),
                )

                raise PaymentError(
                    f"{result.get('message', 'Payment request failed.')} "
                    f"(code={result.get('code')})"
                )

            authority = result.get("authority")

            if not authority:
                raise PaymentError(
                    "Payment gateway did not return an authority."
                )

            payment.authority = authority

            payment.save(
                update_fields=["authority"]
            )

            logger.info(
                "Payment authority created | payment_id=%s authority=%s",
                payment.id,
                authority,
            )

            return {
                "payment_url": result.get("payment_url"),
                "authority": authority,
            }

    def verify_payment(self, payment):

        # --------------------------------------------------
        # Lock payment and check idempotency
        # --------------------------------------------------

        with transaction.atomic():

            payment = (
                payment.__class__
                .objects
                .select_for_update()
                .select_related("order")
                .get(pk=payment.pk)
            )

            # Idempotency
            if payment.status == "success":
                logger.info(
                    "Payment already verified | "
                    "payment_id=%s order_id=%s",
                    payment.id,
                    payment.order_id,
                )

                return {
                    "success": True,
                    "ref_id": payment.ref_id,
                    "card_pan": payment.card_pan,
                    "fee": payment.fee,
                    "fee_type": payment.fee_type,
                    "already_verified": True,
                }

            authority = payment.authority

            logger.info(
                "Verifying payment | payment_id=%s authority=%s",
                payment.id,
                authority,
            )

            result = self.gateway.verify_payment(
                payment,
                authority,
            )

        # --------------------------------------------------
        # Gateway failure
        # --------------------------------------------------

        if not result.get("success"):
            with transaction.atomic():
                payment = (
                    payment.__class__
                    .objects
                    .select_for_update()
                    .select_related("order")
                    .get(pk=payment.pk)
                )

                # A concurrent verification may have succeeded
                # while the gateway request was in progress.
                if payment.status == "success":
                    logger.info(
                        "Ignoring failed gateway result for "
                        "already successful payment | "
                        "payment_id=%s order_id=%s",
                        payment.id,
                        payment.order_id,
                    )

                    return {
                        "success": True,
                        "ref_id": payment.ref_id,
                        "card_pan": payment.card_pan,
                        "fee": payment.fee,
                        "fee_type": payment.fee_type,
                        "already_verified": True,
                    }

                order = (
                    Order.objects
                    .select_for_update()
                    .get(pk=payment.order_id)
                )

                # Only a pending payment can trigger cancellation.
                # This prevents duplicate inventory restoration.
                if payment.status == "pending":
                    payment.status = "failed"
                    payment.save(
                        update_fields=["status"],
                    )

                    # Inventory was deducted when the order was
                    # created, so restore it when verification fails.
                    if order.status == Order.STATUS_PENDING:
                        for item in order.items.all():
                            product = (
                                Product.objects
                                .select_for_update()
                                .get(pk=item.product_id)
                            )

                            product.inventory += item.quantity
                            product.save(
                                update_fields=["inventory"],
                            )

                        order.change_status(
                            Order.STATUS_CANCELLED
                        )

                        logger.info(
                            "Payment verification failed; "
                            "order cancelled and inventory restored | "
                            "payment_id=%s order_id=%s",
                            payment.id,
                            order.id,
                        )

                logger.warning(
                    "Payment verification failed | "
                    "payment_id=%s order_id=%s authority=%s code=%s",
                    payment.id,
                    order.id,
                    authority,
                    result.get("code"),
                )

            raise PaymentError(
                f"{result.get('message', 'Payment verification failed.')} "
                f"(code={result.get('code')})"
            )

        # --------------------------------------------------
        # Successful payment transaction
        # --------------------------------------------------

        with transaction.atomic():

            payment = (
                payment.__class__
                .objects
                .select_for_update()
                .select_related("order")
                .get(pk=payment.pk)
            )

            # Another request may have verified the payment
            # while the gateway request was in progress.
            if payment.status == "success":
                logger.info(
                    "Payment already verified | "
                    "payment_id=%s order_id=%s",
                    payment.id,
                    payment.order_id,
                )

                return {
                    "success": True,
                    "ref_id": payment.ref_id,
                    "card_pan": payment.card_pan,
                    "fee": payment.fee,
                    "fee_type": payment.fee_type,
                    "already_verified": True,
                }

            # --------------------------------------------------
            # Lock order and validate its state
            # --------------------------------------------------

            order = (
                Order.objects
                .select_for_update()
                .get(pk=payment.order_id)
            )

            if order.status != Order.STATUS_PENDING:
                raise PaymentError(
                    "Order is no longer in a payable state."
                )

            # --------------------------------------------------
            # Mark payment successful
            # --------------------------------------------------

            payment.status = "success"
            payment.ref_id = result.get("ref_id")
            payment.card_pan = result.get("card_pan")
            payment.fee = result.get("fee", 0)
            payment.fee_type = result.get("fee_type", "")

            payment.save(
                update_fields=[
                    "status",
                    "ref_id",
                    "card_pan",
                    "fee",
                    "fee_type",
                ]
            )

            # --------------------------------------------------
            # Order state transition
            # --------------------------------------------------

            order.change_status(Order.STATUS_PAID)

            # --------------------------------------------------
            # Coupon usage
            # --------------------------------------------------

            if order.coupon_id is not None:

                coupon = (
                    Coupon.objects
                    .select_for_update()
                    .get(pk=order.coupon_id)
                )

                if CouponUsage.objects.filter(
                        coupon=coupon,
                        user=order.user,
                ).exists():
                    raise PaymentError(
                        "This coupon has already been used by this user."
                    )

                coupon.used_count += 1

                coupon.save(
                    update_fields=["used_count"]
                )

                CouponUsage.objects.create(
                    coupon=coupon,
                    user=order.user,
                )

            logger.info(
                "Payment verified successfully | "
                "payment_id=%s order_id=%s authority=%s ref_id=%s",
                payment.id,
                order.id,
                payment.authority,
                payment.ref_id,
            )

            return {
                "success": True,
                "ref_id": payment.ref_id,
                "card_pan": payment.card_pan,
                "fee": payment.fee,
                "fee_type": payment.fee_type,
            }
