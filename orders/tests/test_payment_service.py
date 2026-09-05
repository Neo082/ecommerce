from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from unittest.mock import patch
from coupons.models import CouponUsage
from account.models import User
from orders.models import Order, Payment
from coupons.models import Coupon
from orders.services.mock_gateway import MockGateway
from orders.services.payment_service import PaymentService
from orders.services.exceptions import PaymentError
import threading
from django.db import close_old_connections, connections
from unittest.mock import MagicMock
from django.test import TestCase, TransactionTestCase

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


    def create_coupon(self):
        now = timezone.now()

        return Coupon.objects.create(
            code="TEST10",
            discount_type=Coupon.DISCOUNT_PERCENTAGE,
            discount_value=Decimal("10"),
            min_order_amount=Decimal("0"),
            usage_limit=10,
            used_count=0,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=1),
            is_active=True,
        )

    def test_successful_payment_increments_coupon_used_count(self):
        coupon = self.create_coupon()

        self.order.coupon = coupon
        self.order.discount_amount = Decimal("10000.00")
        self.order.total_price = Decimal("90000.00")
        self.order.save(
            update_fields=[
                "coupon",
                "discount_amount",
                "total_price",
            ]
        )

        self.payment.amount = Decimal("90000.00")
        self.payment.save(update_fields=["amount"])

        result = self.service.verify_payment(self.payment)

        self.assertTrue(result["success"])

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        coupon.refresh_from_db()

        self.assertEqual(self.payment.status, "success")
        self.assertEqual(coupon.used_count, 1)
        usage = CouponUsage.objects.get(
            coupon=coupon,
            user=self.user,
        )

        self.assertEqual(
            usage.coupon_id,
            coupon.id,
        )

        self.assertEqual(
            usage.user_id,
            self.user.id,
        )

    def test_failed_payment_does_not_increment_coupon_used_count(self):
        coupon = self.create_coupon()

        self.order.coupon = coupon
        self.order.discount_amount = Decimal("10000.00")
        self.order.total_price = Decimal("90000.00")
        self.order.save(
            update_fields=[
                "coupon",
                "discount_amount",
                "total_price",
            ]
        )

        self.payment.amount = Decimal("90000.00")
        self.payment.save(update_fields=["amount"])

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
        coupon.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            coupon.used_count,
            0,
        )

    def test_repeated_payment_verification_does_not_increment_coupon_twice(self):
        coupon = self.create_coupon()

        self.order.coupon = coupon
        self.order.discount_amount = Decimal("10000.00")
        self.order.total_price = Decimal("90000.00")
        self.order.save(
            update_fields=[
                "coupon",
                "discount_amount",
                "total_price",
            ]
        )

        self.payment.amount = Decimal("90000.00")
        self.payment.save(update_fields=["amount"])

        # First verification
        first_result = self.service.verify_payment(self.payment)

        coupon.refresh_from_db()

        self.assertTrue(first_result["success"])
        self.assertEqual(coupon.used_count, 1)

        # Second verification
        second_result = self.service.verify_payment(self.payment)

        coupon.refresh_from_db()
        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertTrue(second_result["success"])
        self.assertTrue(second_result["already_verified"])

        self.assertEqual(
            coupon.used_count,
            1,
        )

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertEqual(
            self.order.status,
            "paid",
        )

    def test_successful_payment_rolls_back_if_coupon_update_fails(self):
        coupon = self.create_coupon()

        self.order.coupon = coupon
        self.order.discount_amount = Decimal("10000.00")
        self.order.total_price = Decimal("90000.00")
        self.order.save(
            update_fields=[
                "coupon",
                "discount_amount",
                "total_price",
            ]
        )

        self.payment.amount = Decimal("90000.00")
        self.payment.save(update_fields=["amount"])

        with patch.object(
                Coupon,
                "save",
                side_effect=RuntimeError("Coupon update failed"),
        ):
            with self.assertRaises(RuntimeError):
                self.service.verify_payment(self.payment)

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        coupon.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "pending",
        )

        self.assertEqual(
            self.order.status,
            "pending",
        )

        self.assertEqual(
            coupon.used_count,
            0,
        )

    def test_successful_payment_without_coupon(self):
        self.assertIsNone(self.order.coupon_id)
        self.assertEqual(self.order.discount_amount, Decimal("0"))

        result = self.service.verify_payment(self.payment)

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertTrue(result["success"])

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertEqual(
            self.order.status,
            "paid",
        )

        self.assertEqual(
            self.payment.ref_id,
            f"REF-{self.payment.id}",
        )

def test_payment_verification_is_idempotent(self):
    self.payment.authority = "MOCK-1"
    self.payment.save(update_fields=["authority"])

    first_result = self.service.verify_payment(self.payment)

    self.payment.refresh_from_db()
    self.order.refresh_from_db()

    self.assertTrue(first_result["success"])
    self.assertEqual(
        self.payment.status,
        "success",
    )
    self.assertEqual(
        self.order.status,
        Order.STATUS_PAID,
    )

    second_result = self.service.verify_payment(self.payment)

    self.payment.refresh_from_db()
    self.order.refresh_from_db()

    self.assertTrue(second_result["success"])
    self.assertTrue(
        second_result["already_verified"]
    )

    self.assertEqual(
        self.payment.status,
        "success",
    )
    self.assertEqual(
        self.order.status,
        Order.STATUS_PAID,
    )

class PaymentVerificationConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = User.objects.create_user(
            email="concurrency@example.com",
            username="concurrencyuser",
            phone_number="09123456788",
            password="test12345",
        )

        self.order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100000.00"),
            status=Order.STATUS_PENDING,
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=Decimal("100000.00"),
            status="pending",
            authority="MOCK-CONCURRENT",
        )

    def test_concurrent_verification_is_idempotent(self):
        barrier = threading.Barrier(2)

        results = []
        errors = []

        def verify():
            close_old_connections()

            try:
                gateway = MockGateway()
                service = PaymentService(gateway)

                barrier.wait()

                result = service.verify_payment(
                    Payment.objects.get(
                        pk=self.payment.pk
                    )
                )

                results.append(result)

            except Exception as exc:
                errors.append(exc)

            finally:
                connections.close_all()

        thread_1 = threading.Thread(target=verify)
        thread_2 = threading.Thread(target=verify)

        thread_1.start()
        thread_2.start()

        thread_1.join()
        thread_2.join()

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_PAID,
        )

        self.assertEqual(
            len(results) + len(errors),
            2,
        )

        successful_results = [
            result
            for result in results
            if result.get("success")
        ]

        self.assertGreaterEqual(
            len(successful_results),
            1,
        )

def test_concurrent_payment_request_is_locked(self):
    payment_id = self.payment.id

    with patch.object(
        self.gateway,
        "request_payment",
        return_value={
            "success": True,
            "code": 100,
            "authority": f"MOCK-{payment_id}",
            "payment_url": f"http://mock/pay/{payment_id}",
        },
    ) as mock_request:

        result = self.service.request_payment(self.payment)

    self.payment.refresh_from_db()

    self.assertEqual(
        result["authority"],
        f"MOCK-{payment_id}",
    )

    self.assertEqual(
        self.payment.authority,
        f"MOCK-{payment_id}",
    )

    mock_request.assert_called_once_with(
        self.payment,
    )

class PaymentServiceConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = User.objects.create_user(
            email="concurrency@example.com",
            username="concurrencyuser",
            phone_number="09120000000",
            password="test12345",
        )

        self.order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100000.00"),
            status=Order.STATUS_PENDING,
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=Decimal("100000.00"),
            status="pending",
        )

    def test_concurrent_payment_requests_are_serialized(self):
        barrier = threading.Barrier(2)

        results = []
        errors = []

        results_lock = threading.Lock()

        def worker():
            close_old_connections()

            try:
                payment = Payment.objects.get(
                    pk=self.payment.pk,
                )

                gateway = MagicMock()

                gateway.request_payment.return_value = {
                    "success": True,
                    "code": 100,
                    "authority": f"MOCK-{payment.id}",
                    "payment_url": (
                        f"http://mock/pay/{payment.id}"
                    ),
                }

                service = PaymentService(gateway)

                barrier.wait()

                result = service.request_payment(payment)

                with results_lock:
                    results.append(result)

            except Exception as exc:
                with results_lock:
                    errors.append(exc)


            finally:

                connections.close_all()

        try:
            thread1 = threading.Thread(
                target=worker,
                name="payment-worker-1",
            )

            thread2 = threading.Thread(
                target=worker,
                name="payment-worker-2",
            )

            thread1.start()
            thread2.start()

            thread1.join()
            thread2.join()

        finally:
            close_old_connections()

        self.assertEqual(
            errors,
            [],
            f"Concurrent payment requests failed: {errors}",
        )

        self.assertEqual(
            len(results),
            2,
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.authority,
            f"MOCK-{self.payment.id}",
        )
def test_failed_payment_cannot_be_verified_again(self):
    self.payment.authority = "MOCK-1"
    self.payment.status = "failed"
    self.payment.save(
        update_fields=[
            "authority",
            "status",
        ]
    )

    with self.assertRaises(PaymentError):
        self.service.verify_payment(self.payment)

    self.payment.refresh_from_db()

    self.assertEqual(
        self.payment.status,
        "failed",
    )

    self.order.refresh_from_db()

    self.assertEqual(
        self.order.status,
        "pending",
    )

def test_successful_payment_cannot_be_failed(self):
    self.payment.status = "success"
    self.payment.authority = "MOCK-1"
    self.payment.save(
        update_fields=[
            "status",
            "authority",
        ]
    )

    self.order.change_status(
        Order.STATUS_PAID
    )

    self.payment.refresh_from_db()
    self.order.refresh_from_db()

    self.assertEqual(
        self.payment.status,
        "success",
    )

    self.assertEqual(
        self.order.status,
        Order.STATUS_PAID,
    )