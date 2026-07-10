from .gateway import PaymentGateway
from .exceptions import PaymentError

class PaymentService:

    def __init__(self, gateway: PaymentGateway):
        self.gateway = gateway

    def request_payment(self, payment):
        result = self.gateway.request_payment(payment)

        if not result["success"]:
            raise PaymentError(
                f"Payment request failed. Code: {result['code']}"
            )

        payment.authority = result["authority"]
        payment.save(update_fields=["authority"])

        return {
            "payment_url": result["payment_url"],
            "authority": result["authority"],
        }

    def verify_payment(self, payment, authority):
        result = self.gateway.verify_payment(payment, authority)

        return result
