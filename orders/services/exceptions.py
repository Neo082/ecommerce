class PaymentError(Exception):
    """Base exception for payment services."""


class GatewayConnectionError(PaymentError):
    """Raised when the gateway cannot be reached."""


class GatewayTimeoutError(PaymentError):
    """Raised when the gateway request times out."""


class PaymentVerificationError(PaymentError):
    """Raised when payment verification fails."""
