from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase
from rest_framework.test import APIRequestFactory
from rest_framework.exceptions import ValidationError
from account.models import User
from carts.models import Cart, CartItem
from products.models import Category, Product
from orders.models import Order, Payment
from orders.serializers import CreateOrderSerializer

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
    def test_create_order_success(self):

        serializer = CreateOrderSerializer(
            data={},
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
            data={},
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
            data={},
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
            data={},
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
            data={},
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
            data={},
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

