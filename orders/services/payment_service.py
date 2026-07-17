
from .gateway import PaymentGateway
from .exceptions import PaymentError
import logging

logger = logging.getLogger("payment")

class PaymentService:

    def __init__(self, gateway: PaymentGateway):
        self.gateway = gateway

    def request_payment(self, payment):
        logger.info(
            "Starting payment | payment_id=%s order_id=%s amount=%s",
            payment.id,
            payment.order.id,
            payment.amount,
        )

        result = self.gateway.request_payment(payment)

        if not result["success"]:
            logger.warning(
                "Payment request failed | payment_id=%s order_id=%s code=%s message=%s",
                payment.id,
                payment.order.id,
                result.get("code"),
                result.get("message"),
            )

            raise PaymentError(
                f"{result.get('message', 'Payment request failed.')} "
                f"(code={result.get('code')})"
            )

        payment.authority = result["authority"]
        payment.save(update_fields=["authority"])

        logger.info(
            "Payment authority created | payment_id=%s authority=%s",
            payment.id,
            payment.authority,
        )

        return {
            "payment_url": result["payment_url"],
            "authority": result["authority"],
        }

    def verify_payment(self, payment):
        authority = payment.authority

        logger.info(
            "Verifying payment | payment_id=%s authority=%s",
            payment.id,
            authority,
        )

        result = self.gateway.verify_payment(payment, authority)

        if not result.get("success"):
            payment.status = "failed"
            payment.save(update_fields=["status"])

            logger.warning(
                "Payment verification failed | payment_id=%s authority=%s code=%s",
                payment.id,
                authority,
                result.get("code"),
            )

            raise PaymentError(
                f"{result.get('message', 'Payment verification failed.')} "
                f"(code={result.get('code')})"
            )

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

        logger.info(
            "Payment verified successfully | payment_id=%s authority=%s ref_id=%s",
            payment.id,
            authority,
            payment.ref_id,
        )

        return result
