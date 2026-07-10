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
    def merchant_id(self):
        return self.config["MERCHANT_ID"]

    @property
    def callback_url(self):
        return self.config["CALLBACK_URL"]

    @property
    def request_url(self):
        return self.config["REQUEST_URL"]

    @property
    def verify_url(self):
        return self.config["VERIFY_URL"]

    @property
    def start_pay_url(self):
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
        """
        Send POST request to ZarinPal and return JSON response.
        """
        try:
            response = self.session.post(
                url,
                json=payload,
                headers=self._headers(),
                timeout=self.timeout,
            )

            response.raise_for_status()

            return response.json()

        except Timeout as exc:
            logger.exception("Gateway request timed out.")
            raise GatewayTimeoutError(
                "Gateway request timed out."
            ) from exc

        except ConnectionError as exc:
            logger.exception("Could not connect to payment gateway.")
            raise GatewayConnectionError(
                "Could not connect to payment gateway."
            ) from exc

        except RequestException as exc:
            logger.exception("Unexpected gateway error.")
            raise PaymentError(
                "Unexpected gateway error."
            ) from exc

    def request_payment(self, payment):
        payload = {
            "merchant_id": self.merchant_id,
            "amount": self._amount(payment),
            "description": self._description(payment),
            "callback_url": self.callback_url,
        }

        data = self._post(self.request_url, payload)

        response_data = data.get("data", {})

        return {
            "success": response_data.get("code") == 100,
            "code": response_data.get("code"),
            "authority": response_data.get("authority"),
            "payment_url": (
                f"{self.start_pay_url}{response_data.get('authority')}"
                if response_data.get("authority")
                else None
            ),
            "raw": data,
        }

    def verify_payment(self, payment, authority):
        payload = {
            "merchant_id": self.merchant_id,
            "amount": self._amount(payment),
            "authority": authority,
        }

        data = self._post(self.verify_url, payload)

        response_data = data.get("data", {})

        return {
            "success": response_data.get("code") == 100,
            "code": response_data.get("code"),
            "ref_id": response_data.get("ref_id"),
            "card_pan": response_data.get("card_pan"),
            "fee": response_data.get("fee"),
            "fee_type": response_data.get("fee_type"),
            "raw": data,
        }
