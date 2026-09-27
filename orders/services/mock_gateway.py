from django.conf import settings

from .gateway import PaymentGateway


class MockGateway(PaymentGateway):
    """
    Fake payment gateway for local development and testing.
    """

    def request_payment(self, payment):
        authority = f"MOCK-{payment.id}"

        return {
            "success": True,
            "code": 100,
            "authority": authority,
            "payment_url": (
                f"{settings.FRONTEND_URL.rstrip('/')}"
                f"/api/orders/payments/mock/{authority}/"
            ),
        }

    def verify_payment(self, payment, authority):
        return {
            "success": True,
            "code": 100,
            "ref_id": f"REF-{payment.id}",
            "card_pan": "6037********1234",
            "fee": 0,
            "fee_type": "Merchant",
        }
