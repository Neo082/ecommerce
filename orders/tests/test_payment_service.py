from decimal import Decimal

from django.test import TestCase
from unittest.mock import patch
from account.models import User
from orders.models import Order, Payment
from orders.services.mock_gateway import MockGateway
from orders.services.payment_service import PaymentService
from orders.services.exceptions import PaymentError

class PaymentServiceTests(TestCase):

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
        self.service = PaymentService(self.gateway)

    def test_request_payment_success(self):
        result = self.service.request_payment(self.payment)

        self.payment.refresh_from_db()

        self.assertEqual(self.payment.authority,f"MOCK-{self.payment.id}",)

        self.assertIn("payment_url", result)
        self.assertIn("authority", result)

        self.assertEqual(result["authority"],f"MOCK-{self.payment.id}",)
    def test_verify_payment_success(self):
        self.payment.authority = "MOCK-1"
        self.payment.save()

        result = self.service.verify_payment(self.payment)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertEqual(
            self.payment.ref_id,
            f"REF-{self.payment.id}",
        )

        self.assertEqual(
            self.payment.card_pan,
            "6037********1234",
        )

        self.assertTrue(result["success"])


    def test_verify_payment_failed(self):
        self.payment.authority = "MOCK-1"
        self.payment.save()

        with patch.object(
            self.gateway,
            "verify_payment",
            return_value={
                "success": False,
                "code": -22,
                "message": "Verification failed",
            },
        ):
            with self.assertRaises(PaymentError):
                self.service.verify_payment(self.payment)

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "failed",
        )
    def test_request_payment_failed(self):
        with patch.object(
            self.gateway,
            "request_payment",
            return_value={
                "success": False,
                "code": -1,
                "message": "Gateway unavailable",
            },
        ):
            with self.assertRaises(PaymentError):
                self.service.request_payment(self.payment)

        self.payment.refresh_from_db()

        self.assertIsNone(self.payment.authority)
