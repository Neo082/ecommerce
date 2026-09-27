from decimal import Decimal

from django.urls import reverse
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from account.models import User
from products.models import Category, Product
from wishlists.models import Wishlist, WishlistItem


@override_settings(SECURE_SSL_REDIRECT=False)
class WishlistAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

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

        self.client.force_authenticate(self.user)

    def test_get_my_wishlist(self):
        wishlist = Wishlist.objects.create(user=self.user)

        WishlistItem.objects.create(
            wishlist=wishlist,
            product=self.product,
        )

        response = self.client.get(
            reverse("wishlist-detail")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

    def test_add_product_to_wishlist(self):
        response = self.client.post(
            reverse("wishlist-add"),
            {
                "product_id": self.product.id,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertEqual(
            WishlistItem.objects.count(),
            1,
        )

    def test_add_duplicate_product(self):
        wishlist = Wishlist.objects.create(user=self.user)

        WishlistItem.objects.create(
            wishlist=wishlist,
            product=self.product,
        )

        response = self.client.post(
            reverse("wishlist-add"),
            {
                "product_id": self.product.id,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_remove_product_from_wishlist(self):
        wishlist = Wishlist.objects.create(user=self.user)

        WishlistItem.objects.create(
            wishlist=wishlist,
            product=self.product,
        )

        response = self.client.post(
            reverse("wishlist-remove"),
            {
                "product_id": self.product.id,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            WishlistItem.objects.count(),
            0,
        )

    def test_unauthorized_user(self):
        self.client.force_authenticate(user=None)

        response = self.client.get(
            reverse("wishlist-detail")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
