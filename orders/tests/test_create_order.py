from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory
from rest_framework.exceptions import ValidationError

from account.models import User, Address
from carts.models import Cart, CartItem
from products.models import Category, Product
from orders.models import Order, Payment
from orders.serializers import CreateOrderSerializer
from coupons.models import Coupon
from unittest.mock import patch
class CreateOrderSerializerTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com",
            username="testuser",
            phone_number="09123456789",
            password="test12345",
        )

        self.category = Category.objects.create(
            name="Electronics",
            slug="electronics",
        )

        self.product = Product.objects.create(
            category=self.category,
            name="Laptop",
            slug="laptop",
            description="Test product",
            price=Decimal("100000.00"),
            inventory=10,
            is_active=True,
        )

        self.cart = Cart.objects.create(user=self.user)

        CartItem.objects.create(
            cart=self.cart,
            product=self.product,
            quantity=2,
        )

        self.factory = APIRequestFactory()

        self.request = self.factory.post("/api/orders/")

        self.request.user = self.user

        self.address = Address.objects.create(
            user=self.user,
            title="Home",
            recipient_name="Test User",
            phone_number="09123456789",
            province="Tehran",
            city="Tehran",
            postal_code="1234567890",
            address="Test street, Test alley",
        )

        self.order_data = {
            "address_id": self.address.id,
        }
    def test_create_order_success(self):

        serializer = CreateOrderSerializer(
            data=self.order_data,
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid())

        order = serializer.save()

        self.assertEqual(
            Order.objects.count(),
            1,
        )

        self.assertEqual(
            Payment.objects.count(),
            1,
        )

        self.assertEqual(
            order.total_price,
            Decimal("200000.00"),
        )

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.inventory,
            8,
        )

        self.assertFalse(
            self.cart.items.exists(),
        )
    def test_create_order_with_empty_cart(self):
        self.cart.items.all().delete()

        serializer = CreateOrderSerializer(
            data=self.order_data,
            context={"request": self.request},
        )

        self.assertFalse(serializer.is_valid())

        self.assertIn(
            "Cart is empty",
            str(serializer.errors),
        )

        self.assertEqual(
            Order.objects.count(),
            0,
        )

        self.assertEqual(
            Payment.objects.count(),
            0,
        )
    def test_create_order_with_insufficient_inventory(self):
        cart_item = self.cart.items.first()
        cart_item.quantity = 20
        cart_item.save()

        serializer = CreateOrderSerializer(
            data=self.order_data,
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid())

        with self.assertRaises(ValidationError):
            serializer.save()

        self.assertEqual(
            Order.objects.count(),
            0,
        )

        self.assertEqual(
            Payment.objects.count(),
            0,
        )

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.inventory,
            10,
        )
    def test_create_order_items_and_total_price(self):
        serializer = CreateOrderSerializer(
            data=self.order_data,
            context={"request": self.request},
       )

        self.assertTrue(serializer.is_valid())

        order = serializer.save()

        self.assertEqual(
            order.items.count(),
            1,
        )

        order_item = order.items.first()

        self.assertEqual(
            order_item.product,
            self.product,
        )

        self.assertEqual(
            order_item.quantity,
            2,
        )

        self.assertEqual(
            order_item.price,
            Decimal("100000.00"),
        )

        self.assertEqual(
            order.total_price,
            Decimal("200000.00"),
        )
    def test_create_order_creates_pending_payment(self):
        serializer = CreateOrderSerializer(
            data=self.order_data,
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid())

        order = serializer.save()

        payment = Payment.objects.get(order=order)

        self.assertEqual(
            payment.amount,
            Decimal("200000.00"),
        )

        self.assertEqual(
            payment.status,
            "pending",
        )

        self.assertEqual(
            payment.order,
            order,
        )

        self.assertIsNone(
            payment.authority,
        )
    @patch("orders.serializers.Payment.objects.create")
    def test_create_order_is_atomic(self, mock_payment_create):
        mock_payment_create.side_effect = Exception("Database Error")

        serializer = CreateOrderSerializer(
            data=self.order_data,
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid())

        with self.assertRaises(Exception):
            serializer.save()

        self.assertEqual(
            Order.objects.count(),
            0,
        )

        self.assertEqual(
            Payment.objects.count(),
            0,
        )

        self.assertEqual(
            self.cart.items.count(),
            1,
        )

        self.product.refresh_from_db()

        self.assertEqual(
            self.product.inventory,
            10,
        )

    def create_coupon(
        self,
        code="WELCOME10",
        discount_type=Coupon.DISCOUNT_PERCENTAGE,
        discount_value=Decimal("10.00"),
        min_order_amount=Decimal("0.00"),
        max_discount_amount=None,
    ):
        now = timezone.now()

        return Coupon.objects.create(
            code=code,
            description="Test coupon",
            discount_type=discount_type,
            discount_value=discount_value,
            min_order_amount=min_order_amount,
            max_discount_amount=max_discount_amount,
            usage_limit=100,
            used_count=0,
            valid_from=now - timedelta(days=1),
            valid_until=now + timedelta(days=7),
            is_active=True,
        )

    def test_create_order_with_percentage_coupon(self):
        coupon = self.create_coupon(
            discount_value=Decimal("10.00"),
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": coupon.code,
            },
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        order = serializer.save()

        self.assertEqual(
            order.coupon,
            coupon,
        )

        self.assertEqual(
            order.discount_amount,
            Decimal("20000.00"),
        )

        self.assertEqual(
            order.total_price,
            Decimal("180000.00"),
        )

        payment = Payment.objects.get(order=order)

        self.assertEqual(
            payment.amount,
            Decimal("180000.00"),
        )

    def test_create_order_with_fixed_coupon(self):
        coupon = self.create_coupon(
            code="FIXED20K",
            discount_type=Coupon.DISCOUNT_FIXED,
            discount_value=Decimal("20000.00"),
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": coupon.code,
            },
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        order = serializer.save()

        self.assertEqual(
            order.coupon,
            coupon,
        )

        self.assertEqual(
            order.discount_amount,
            Decimal("20000.00"),
        )

        self.assertEqual(
            order.total_price,
            Decimal("180000.00"),
        )

    def test_create_order_respects_max_discount_amount(self):
        coupon = self.create_coupon(
            code="MAX15K",
            discount_value=Decimal("20.00"),
            max_discount_amount=Decimal("15000.00"),
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": coupon.code,
            },
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        order = serializer.save()

        self.assertEqual(
            order.discount_amount,
            Decimal("15000.00"),
        )

        self.assertEqual(
            order.total_price,
            Decimal("185000.00"),
        )

    def test_create_order_with_invalid_coupon(self):
        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": "DOESNOTEXIST",
            },
            context={"request": self.request},
        )

        self.assertFalse(serializer.is_valid())

        self.assertIn(
            "coupon_code",
            serializer.errors,
        )

        self.assertEqual(
            Order.objects.count(),
            0,
        )

        self.assertEqual(
            Payment.objects.count(),
            0,
        )

    def test_create_order_with_expired_coupon(self):
        now = timezone.now()

        coupon = Coupon.objects.create(
            code="EXPIRED",
            description="Expired coupon",
            discount_type=Coupon.DISCOUNT_PERCENTAGE,
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("0.00"),
            usage_limit=100,
            used_count=0,
            valid_from=now - timedelta(days=7),
            valid_until=now - timedelta(days=1),
            is_active=True,
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": coupon.code,
            },
            context={"request": self.request},
        )

        self.assertFalse(serializer.is_valid())

        self.assertIn(
            "coupon_code",
            serializer.errors,
        )

        self.assertEqual(
            Order.objects.count(),
            0,
        )

    def test_create_order_coupon_below_minimum_order_amount(self):
        coupon = self.create_coupon(
            code="MIN500K",
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("500000.00"),
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": coupon.code,
            },
            context={"request": self.request},
        )

        self.assertFalse(serializer.is_valid())

        self.assertIn(
            "coupon_code",
            serializer.errors,
        )

        self.assertEqual(
            Order.objects.count(),
            0,
        )

    def test_create_order_coupon_code_is_case_insensitive(self):
        self.create_coupon(
            code="WELCOME10",
            discount_value=Decimal("10.00"),
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": "welcome10",
            },
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        order = serializer.save()

        self.assertEqual(
            order.discount_amount,
            Decimal("20000.00"),
        )

        self.assertEqual(
            order.total_price,
            Decimal("180000.00"),
        )

    def test_create_order_does_not_increment_coupon_usage(self):
        coupon = self.create_coupon(
            discount_value=Decimal("10.00"),
        )

        serializer = CreateOrderSerializer(
            data={
                **self.order_data,
                "coupon_code": coupon.code,
            },
            context={"request": self.request},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

        order = serializer.save()

        coupon.refresh_from_db()

        self.assertEqual(
            order.coupon,
            coupon,
        )

        self.assertEqual(
            coupon.used_count,
            0,
        )