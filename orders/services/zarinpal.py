import logging
from decimal import Decimal

import requests
from django.conf import settings
from requests.exceptions import (
    ConnectionError,
    RequestException,
    Timeout,
)

from .exceptions import (
    GatewayConnectionError,
    GatewayTimeoutError,
    PaymentError,
)
from .gateway import PaymentGateway

logger = logging.getLogger("shop")


class ZarinpalGateway(PaymentGateway):
    """
    ZarinPal payment gateway implementation.
    """

    def __init__(self):
        self.session = requests.Session()
        self.config = settings.PAYMENT
        self.timeout = self.config["TIMEOUT"]

    @property
    def merchant_id(self) -> str:
        return self.config["MERCHANT_ID"]

    @property
    def callback_url(self)-> str:
        return self.config["CALLBACK_URL"]

    @property
    def request_url(self)-> str:
        return self.config["REQUEST_URL"]

    @property
    def verify_url(self)-> str:
        return self.config["VERIFY_URL"]

    @property
    def start_pay_url(self)-> str:
        return self.config["START_PAY_URL"]

    def _headers(self):
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _amount(self, payment):
        """
        Convert Decimal amount to integer.
        """
        return int(Decimal(payment.amount))

    def _description(self, payment):
        return f"Order #{payment.order.id}"

    def _post(self, url: str, payload: dict) -> dict:
        try:
                response = self.session.post(
                url,
                json=payload,
                headers=self._headers(),
                timeout=self.timeout,
                )

        except Timeout as exc:
                raise PaymentError("Payment gateway timeout.") from exc

        except ConnectionError as exc:
                raise PaymentError("Unable to connect to payment gateway.") from exc

        except RequestException as exc:
                raise PaymentError("Unexpected gateway connection error.") from exc

        try:
                data = response.json()
        except ValueError as exc:
                raise PaymentError("Invalid response received from payment gateway.") from exc

        return data

    def request_payment(self, payment):
        payload = {
            "merchant_id": self.merchant_id,
            "amount": self._amount(payment),
            "description": self._description(payment),
            "callback_url": self.callback_url,
        }

        result = self._post(self.request_url, payload)

        if result.get("errors"):
            return {
                "success": False,
                "code": result["errors"].get("code"),
                "message": result["errors"].get("message"),
                "raw": result,
            }

        data = result.get("data", {})

        return {
            "success": data.get("code") == 100,
            "code": data.get("code"),
            "authority": data.get("authority"),
            "payment_url": (
                f"{self.start_pay_url}{data['authority']}"
                if data.get("authority")
                else None
            ),
            "raw": result,
        }

    def verify_payment(self, payment, authority):
        payload = {
            "merchant_id": self.merchant_id,
            "amount": self._amount(payment),
            "authority": authority,
        }

        result = self._post(self.verify_url, payload)

        if result.get("errors"):
            return {
                "success": False,
                "code": result["errors"].get("code"),
                "message": result["errors"].get("message"),
                "raw": result,
            }

        data = result.get("data", {})

        return {
            "success": data.get("code") == 100,
            "code": data.get("code"),
            "ref_id": data.get("ref_id"),
            "card_pan": data.get("card_pan"),
            "fee": data.get("fee"),
            "fee_type": data.get("fee_type"),
            "raw": result,
        }
