from django.test import TestCase
from django.conf import settings

from orders.services.gateway_factory import GatewayFactory
from orders.services.mock_gateway import MockGateway
from orders.services.zarinpal import ZarinpalGateway


class GatewayFactoryTests(TestCase):

    def test_returns_mock_gateway_when_configured(self):
        settings.PAYMENT["BACKEND"] = "mock"

        gateway = GatewayFactory.create()

        self.assertIsInstance(gateway, MockGateway)

    def test_returns_zarinpal_gateway_when_configured(self):
        settings.PAYMENT["BACKEND"] = "zarinpal"

        gateway = GatewayFactory.create()

        self.assertIsInstance(gateway, ZarinpalGateway)
