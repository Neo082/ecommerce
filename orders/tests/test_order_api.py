from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from carts.models import Cart, CartItem
from orders.models import Order
from products.models import Product
from products.models import Product, Category

User = get_user_model()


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
            reverse("create-order")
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

        response = self.client.post(url)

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

        response = self.client.post(url)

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
            reverse("create-order")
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
    def test_order_detail_other_user_returns_404(self):
        user1 = self.create_user(
            username="user1",
            email="user1@test.com",
            phone_number="09111111111",
        )

        user2 = self.create_user(
            username="user2",
            email="user2@test.com",
            phone_number="09222222222",
        )

        order = Order.objects.create(
            user=user1,
            total_price=100000,
            status=Order.STATUS_PENDING,
        )

        self.client.force_authenticate(user=user2)

        url = reverse("order-detail", args=[order.id])
        response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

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
