from decimal import Decimal

from django.conf import settings
from django.test import TestCase

from account.models import User
from orders.models import Order, Payment
from orders.services.mock_gateway import MockGateway


class MockGatewayTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com",
            username="testuser",
            phone_number="09123456789",
            password="test12345",
        )

        self.order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100000.00"),
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=Decimal("100000.00"),
        )

        self.gateway = MockGateway()
    def test_request_payment_success(self):
        result = self.gateway.request_payment(self.payment)

        self.assertTrue(result["success"])

        self.assertEqual(
            result["authority"],
            f"MOCK-{self.payment.id}",
        )

        self.assertEqual(
            result["payment_url"],
            (
                f"{settings.FRONTEND_URL.rstrip('/')}"
                f"/api/orders/payments/mock/MOCK-{self.payment.id}/"
            ),
        )

        self.assertIn(
            "payment_url",
            result,
        )

        self.assertEqual(
            result["code"],
            100,
        )

    def test_verify_payment_success(self):
        result = self.gateway.verify_payment(
            self.payment,
            f"MOCK-{self.payment.id}",
        )

        self.assertTrue(result["success"])

        self.assertEqual(
            result["code"],
            100,
        )

        self.assertEqual(
            result["ref_id"],
            f"REF-{self.payment.id}",
        )

        self.assertEqual(
            result["card_pan"],
            "6037********1234",
        )

        self.assertEqual(
            result["fee"],
            0,
        )

        self.assertEqual(
            result["fee_type"],
            "Merchant",
        )

    def test_request_payment_response_structure(self):
        result = self.gateway.request_payment(self.payment)

        expected_keys = {
            "success",
            "code",
            "authority",
            "payment_url",
        }

        self.assertEqual(
            set(result.keys()),
            expected_keys,
        )

    def test_verify_payment_response_structure(self):
        result = self.gateway.verify_payment(
            self.payment,
            f"MOCK-{self.payment.id}",
        )

        expected_keys = {
            "success",
            "code",
            "ref_id",
            "card_pan",
            "fee",
            "fee_type",
        }

        self.assertEqual(
            set(result.keys()),
            expected_keys,
        )
