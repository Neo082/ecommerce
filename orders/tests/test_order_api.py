from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.test import override_settings

from rest_framework import status
from rest_framework.test import APITestCase

from carts.models import Cart, CartItem
from account.models import Address
from orders.models import Order, OrderItem

from products.models import Product, Category
from django.db.models.deletion import ProtectedError

User = get_user_model()


@override_settings(SECURE_SSL_REDIRECT=False)
class OrderAPITestCase(APITestCase):

    def setUp(self):

        self.user = User.objects.create_user(
            username="neo",
            email="neo@test.com",
            phone_number="09120000001",
            password="12345678",
        )

        self.client.force_authenticate(self.user)

        self.category = Category.objects.create(
            name="Mobile",
            slug="mobile",
        )

        self.product = Product.objects.create(
            category=self.category,
            name="Phone",
            slug="phone",
            description="Test Product",
            price=Decimal("100.00"),
            inventory=10,
        )

        self.cart = Cart.objects.create(
            user=self.user,
        )

        CartItem.objects.create(
            cart=self.cart,
            product=self.product,
            quantity=2,
        )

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

    def create_user(
        self,
        username,
        email,
        phone_number,
        password="12345678",
    ):
        return User.objects.create_user(
            username=username,
            email=email,
            phone_number=phone_number,
            password=password,
        )

    def test_order_detail_success(self):

        response = self.client.post(
            reverse("create-order"),
            {"address_id": self.address.id},
            format="json",
        )

        order = Order.objects.get(
            id=response.data["order_id"]
        )

        url = reverse(
            "order-detail",
            kwargs={"pk": order.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["id"],
            order.id,
        )

        self.assertEqual(
            response.data["status"],
            order.status,
        )

    def test_create_order_api_success(self):

        url = reverse("create-order")

        response = self.client.post(
            url,
            {"address_id": self.address.id},
            format="json",
        )

        print(response.status_code)
        print(response.headers)
        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            Order.objects.count(),
            1
        )

        order = Order.objects.first()

        self.assertEqual(
            order.user,
            self.user
        )

        self.assertEqual(
            order.total_price,
            Decimal("200")
        )

    def test_create_order_api_empty_cart(self):

        self.cart.items.all().delete()

        url = reverse("create-order")

        response = self.client.post(
            url,
            {"address_id": self.address.id},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )

        self.assertEqual(
            Order.objects.count(),
            0
        )
    def test_create_order_requires_authentication(self):

        self.client.force_authenticate(user=None)

        url = reverse("create-order")

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.assertEqual(
            Order.objects.count(),
            0,
        )
    def test_order_detail_other_user_returns_404(self):

        response = self.client.post(
            reverse("create-order"),
            {"address_id": self.address.id},
            format="json",
        )

        order = Order.objects.get(
            id=response.data["order_id"]
        )

        other_user = User.objects.create_user(
            username="other",
            email="other@test.com",
            phone_number="09120000002",
            password="12345678",
        )

        self.client.force_authenticate(other_user)

        url = reverse(
            "order-detail",
            kwargs={"pk": order.pk},
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_my_orders_list_only_returns_user_orders(self):
        other_user = self.create_user(
            username="other",
            email="other@test.com",
            phone_number="09333333333",
        )

        my_order = Order.objects.create(
            user=self.user,
            total_price=100,
            status=Order.STATUS_PENDING,
        )

        Order.objects.create(
            user=other_user,
            total_price=200,
            status=Order.STATUS_PENDING,
        )

        url = reverse("my-orders")

        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["id"], my_order.id)

    def test_cancel_pending_order_success(self):
        order = Order.objects.create(
            user=self.user,
            total_price=100,
            status=Order.STATUS_PENDING,
        )

        url = reverse("cancel-order", args=[order.id])

        response = self.client.post(url)

        order.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(order.status, Order.STATUS_CANCELLED)

    def test_cancel_paid_order_returns_400(self):
        order = Order.objects.create(
            user=self.user,
            total_price=100,
            status=Order.STATUS_PAID,
        )

        url = reverse("cancel-order", args=[order.id])

        response = self.client.post(url)

        order.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(order.status, Order.STATUS_PAID)

    def test_cancel_other_user_order_returns_404(self):
        other_user = self.create_user(
            username="other2",
            email="other2@test.com",
            phone_number="09444444444",
        )

        order = Order.objects.create(
            user=other_user,
            total_price=100,
            status=Order.STATUS_PENDING,
        )

        url = reverse("cancel-order", args=[order.id])

        response = self.client.post(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_product_used_in_order_is_protected(self):
        order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100.00"),
            status=Order.STATUS_PENDING,
        )

        order_item = OrderItem.objects.create(
            order=order,
            product=self.product,
            quantity=1,
            price=Decimal("100.00"),
        )

        with self.assertRaises(ProtectedError):
            self.product.delete()

        self.assertTrue(
            Product.objects.filter(id=self.product.id).exists()
        )

        self.assertTrue(
            Order.objects.filter(id=order.id).exists()
        )

        self.assertTrue(
            OrderItem.objects.filter(id=order_item.id).exists()
        )
