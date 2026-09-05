import threading
from datetime import timedelta
from decimal import Decimal

from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from account.models import User
from products.models import Category, Product
from orders.models import Order, OrderItem, Payment
from orders.services.payment_service import PaymentService
from orders.services.mock_gateway import MockGateway
from orders.tasks import auto_cancel_pending_orders


class PendingOrderExpirationTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="expiration_user",
            email="expiration@example.com",
            password="TestPassword123!",
        )

        self.category = Category.objects.create(
            name="Expiration Category",
            slug="expiration-category",
        )

        self.product = Product.objects.create(
            name="Expiration Product",
            slug="expiration-product",
            description="Test product",
            price=Decimal("100.00"),
            inventory=5,
            weight=1,
            is_active=True,
            category=self.category,
        )

        self.order = Order.objects.create(
            user=self.user,
            status=Order.STATUS_PENDING,
            total_price=Decimal("200.00"),
        )

        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            quantity=2,
            price=self.product.price,
        )

        Payment.objects.create(
            order=self.order,
            amount=self.order.total_price,
            status="pending",
        )

        # Simulate an order that is older than the
        # 30-minute payment expiration timeout.
        Order.objects.filter(
            pk=self.order.pk
        ).update(
            created_at=timezone.now() - timedelta(minutes=31)
        )

        # Simulate the inventory reservation that happened
        # when the order was originally created.
        Product.objects.filter(
            pk=self.product.pk
        ).update(
            inventory=3
        )

    def test_expired_pending_order_is_cancelled_and_inventory_restored(self):
        result = auto_cancel_pending_orders()

        self.order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

        self.assertEqual(
            self.product.inventory,
            5,
        )

        self.assertEqual(
            result,
            "1 orders cancelled",
        )

    def test_fresh_pending_order_is_not_cancelled(self):
        self.order.refresh_from_db()
        self.product.refresh_from_db()

        original_inventory = self.product.inventory

        Order.objects.filter(
            pk=self.order.pk
        ).update(
            created_at=timezone.now() - timedelta(minutes=29)
        )

        result = auto_cancel_pending_orders()

        self.order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.STATUS_PENDING,
        )

        self.assertEqual(
            self.product.inventory,
            original_inventory,
        )

        self.assertEqual(
            result,
            "0 orders cancelled",
        )

    def test_paid_order_is_not_cancelled(self):
        Order.objects.filter(
            pk=self.order.pk
        ).update(
            status=Order.STATUS_PAID,
            created_at=timezone.now() - timedelta(minutes=31),
        )

        self.product.refresh_from_db()
        original_inventory = self.product.inventory

        result = auto_cancel_pending_orders()

        self.order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.STATUS_PAID,
        )

        self.assertEqual(
            self.product.inventory,
            original_inventory,
        )

        self.assertEqual(
            result,
            "0 orders cancelled",
        )

    def test_expired_order_is_idempotent(self):
        first_result = auto_cancel_pending_orders()

        self.order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

        self.assertEqual(
            self.product.inventory,
            5,
        )

        self.assertEqual(
            first_result,
            "1 orders cancelled",
        )

        second_result = auto_cancel_pending_orders()

        self.order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

        self.assertEqual(
            self.product.inventory,
            5,
        )

        self.assertEqual(
            second_result,
            "0 orders cancelled",
        )

    def test_multiple_expired_orders_are_cancelled(self):
        second_order = Order.objects.create(
            user=self.user,
            status=Order.STATUS_PENDING,
            total_price=Decimal("100.00"),
        )

        OrderItem.objects.create(
            order=second_order,
            product=self.product,
            quantity=1,
            price=self.product.price,
        )

        Payment.objects.create(
            order=second_order,
            amount=second_order.total_price,
            status="pending",
        )

        Order.objects.filter(
            pk=second_order.pk
        ).update(
            created_at=timezone.now() - timedelta(minutes=31)
        )

        # First order has 2 reserved units and the second has 1.
        Product.objects.filter(
            pk=self.product.pk
        ).update(
            inventory=2
        )

        result = auto_cancel_pending_orders()

        self.order.refresh_from_db()
        second_order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

        self.assertEqual(
            second_order.status,
            Order.STATUS_CANCELLED,
        )

        self.assertEqual(
            self.product.inventory,
            5,
        )

        self.assertEqual(
            result,
            "2 orders cancelled",
        )


class PendingOrderPaymentRaceTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = User.objects.create_user(
            username="race_user",
            email="race@example.com",
            password="TestPassword123!",
        )

        self.category = Category.objects.create(
            name="Race Category",
            slug="race-category",
        )

        self.product = Product.objects.create(
            name="Race Product",
            slug="race-product",
            description="Race test product",
            price=Decimal("100.00"),
            inventory=0,
            weight=1,
            is_active=True,
            category=self.category,
        )

        self.order = Order.objects.create(
            user=self.user,
            status=Order.STATUS_PENDING,
            total_price=Decimal("100.00"),
        )

        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            quantity=1,
            price=self.product.price,
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=self.order.total_price,
            status="pending",
            authority="MOCK-RACE",
        )

        Order.objects.filter(
            pk=self.order.pk
        ).update(
            created_at=timezone.now() - timedelta(minutes=31)
        )

    def test_payment_and_expiration_race_is_consistent(self):
        barrier = threading.Barrier(2)

        results = []
        errors = []

        def expire():
            close_old_connections()

            try:
                barrier.wait()
                result = auto_cancel_pending_orders()
                results.append(("expire", result))

            except Exception as exc:
                errors.append(("expire", exc))

            finally:
                connections.close_all()

        def verify():
            close_old_connections()

            try:
                barrier.wait()

                gateway = MockGateway()
                service = PaymentService(gateway)

                result = service.verify_payment(
                    Payment.objects.get(pk=self.payment.pk)
                )

                results.append(("verify", result))

            except Exception as exc:
                errors.append(("verify", exc))

            finally:
                connections.close_all()

        thread_1 = threading.Thread(target=expire)
        thread_2 = threading.Thread(target=verify)

        thread_1.start()
        thread_2.start()

        thread_1.join()
        thread_2.join()

        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.product.refresh_from_db()

        # One of the two operations must win.
        if self.order.status == Order.STATUS_PAID:
            self.assertEqual(self.payment.status, "success")
            self.assertEqual(self.product.inventory, 0)

        elif self.order.status == Order.STATUS_CANCELLED:
            self.assertNotEqual(self.payment.status, "success")
            self.assertEqual(self.product.inventory, 1)

        else:
            self.fail(
                f"Unexpected final order status: {self.order.status}"
            )

        self.assertEqual(len(results) + len(errors), 2)