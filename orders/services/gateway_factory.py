from django.conf import settings

from .gateway import PaymentGateway
from .mock_gateway import MockGateway
from .zarinpal import ZarinpalGateway


class GatewayFactory:
    """
    Creates the configured payment gateway.
    """

    @staticmethod
    def create() -> PaymentGateway:
        backend = settings.PAYMENT.get("BACKEND", "mock").lower()

        if backend == "zarinpal":
            return ZarinpalGateway()

        if backend == "mock":
            return MockGateway()

        raise ValueError(
            f"Unsupported payment gateway: {backend}"
        )
