
from decimal import Decimal
from django.test import override_settings
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from products.models import Category, Product

from .models import Cart, CartItem


User = get_user_model()


@override_settings(SECURE_SSL_REDIRECT=False)
class CartAPITestCase(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="cartuser",
            email="cartuser@example.com",
            phone_number="09110000001",
            password="TestPassword123!",
        )

        self.other_user = User.objects.create_user(
            username="othercartuser",
            email="othercartuser@example.com",
            phone_number="09110000002",
            password="TestPassword123!",
        )

        self.category = Category.objects.create(
            name="Test Category",
            slug="test-category",
        )

        self.product = Product.objects.create(
            name="Test Product",
            slug="test-product",
            description="Test product description",
            price=Decimal("100000.00"),
            inventory=10,
            weight=1,
            is_active=True,
            category=self.category,
        )

        self.product_two = Product.objects.create(
            name="Test Product Two",
            slug="test-product-two",
            description="Test product description",
            price=Decimal("50000.00"),
            inventory=5,
            weight=1,
            is_active=True,
            category=self.category,
        )

        self.inactive_product = Product.objects.create(
            name="Inactive Product",
            slug="inactive-product",
            description="Inactive product description",
            price=Decimal("75000.00"),
            inventory=10,
            weight=1,
            is_active=False,
            category=self.category,
        )

        self.client.force_authenticate(user=self.user)
    # ------------------------------------------------------------------
    # Cart detail
    # ------------------------------------------------------------------

    def test_authenticated_user_can_get_own_cart(self):
        response = self.client.get("/api/carts/me/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["user"],
            self.user.id,
        )

        self.assertEqual(
            response.data["items"],
            [],
        )

        self.assertEqual(
            Decimal(str(response.data["total_price"])),
            Decimal("0"),
        )

        self.assertTrue(
            Cart.objects.filter(user=self.user).exists()
        )

    def test_unauthenticated_user_cannot_get_cart(self):
        self.client.force_authenticate(user=None)

        response = self.client.get("/api/carts/me/")

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ------------------------------------------------------------------
    # Add to cart
    # ------------------------------------------------------------------

    def test_user_can_add_product_to_cart(self):
        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        cart = Cart.objects.get(user=self.user)

        item = CartItem.objects.get(
            cart=cart,
            product=self.product,
        )

        self.assertEqual(item.quantity, 2)
        self.assertEqual(
            response.data["cart_item_id"],
            item.id,
        )

    def test_unauthenticated_user_cannot_add_product(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_adding_same_product_increases_quantity(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 3,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        cart = Cart.objects.get(user=self.user)

        item = CartItem.objects.get(
            cart=cart,
            product=self.product,
        )

        self.assertEqual(item.quantity, 5)

        self.assertEqual(
            CartItem.objects.filter(
                cart=cart,
                product=self.product,
            ).count(),
            1,
        )

    def test_cannot_add_nonexistent_product(self):
        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": 999999,
                "quantity": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn(
            "product_id",
            response.data,
        )

    def test_cannot_add_inactive_product(self):
        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.inactive_product.id,
                "quantity": 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn(
            "product_id",
            response.data,
        )

        self.assertFalse(
            CartItem.objects.filter(
                product=self.inactive_product
            ).exists()
        )

    def test_cannot_add_zero_quantity(self):
        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 0,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_add_negative_quantity(self):
        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": -1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_add_more_than_inventory(self):
        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": self.product.inventory + 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn(
            "quantity",
            response.data,
        )

    def test_cannot_increase_quantity_beyond_inventory(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 8,
            },
            format="json",
        )

        response = self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 3,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        item = CartItem.objects.get(
            cart__user=self.user,
            product=self.product,
        )

        self.assertEqual(item.quantity, 8)

    # ------------------------------------------------------------------
    # Cart total
    # ------------------------------------------------------------------

    def test_cart_total_price_is_calculated_correctly(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product_two.id,
                "quantity": 3,
            },
            format="json",
        )

        response = self.client.get("/api/carts/me/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        expected_total = (
            self.product.price * 2
            + self.product_two.price * 3
        )

        self.assertEqual(
            Decimal(str(response.data["total_price"])),
            expected_total,
        )

    # ------------------------------------------------------------------
    # Update cart item
    # ------------------------------------------------------------------

    def test_user_can_update_cart_item_quantity(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        response = self.client.patch(
            "/api/carts/update-item/",
            {
                "product_id": self.product.id,
                "quantity": 5,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        item = CartItem.objects.get(
            cart__user=self.user,
            product=self.product,
        )

        self.assertEqual(item.quantity, 5)

    def test_cannot_update_cart_item_beyond_inventory(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        response = self.client.patch(
            "/api/carts/update-item/",
            {
                "product_id": self.product.id,
                "quantity": self.product.inventory + 1,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        item = CartItem.objects.get(
            cart__user=self.user,
            product=self.product,
        )

        self.assertEqual(item.quantity, 2)

    def test_cannot_update_cart_item_with_zero_quantity(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        response = self.client.patch(
            "/api/carts/update-item/",
            {
                "product_id": self.product.id,
                "quantity": 0,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_update_returns_404_for_item_not_in_cart(self):
        response = self.client.patch(
            "/api/carts/update-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthenticated_user_cannot_update_cart(self):
        self.client.force_authenticate(user=None)

        response = self.client.patch(
            "/api/carts/update-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ------------------------------------------------------------------
    # Remove from cart
    # ------------------------------------------------------------------

    def test_user_can_remove_product_from_cart(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        response = self.client.post(
            "/api/carts/remove-item/",
            {
                "product_id": self.product.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            CartItem.objects.filter(
                cart__user=self.user,
                product=self.product,
            ).exists()
        )

    def test_cannot_remove_product_not_in_cart(self):
        response = self.client.post(
            "/api/carts/remove-item/",
            {
                "product_id": self.product.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_cannot_remove_nonexistent_product(self):
        response = self.client.post(
            "/api/carts/remove-item/",
            {
                "product_id": 999999,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_unauthenticated_user_cannot_remove_product(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/carts/remove-item/",
            {
                "product_id": self.product.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ------------------------------------------------------------------
    # Clear cart
    # ------------------------------------------------------------------

    def test_user_can_clear_cart(self):
        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product.id,
                "quantity": 2,
            },
            format="json",
        )

        self.client.post(
            "/api/carts/add-item/",
            {
                "product_id": self.product_two.id,
                "quantity": 1,
            },
            format="json",
        )

        response = self.client.delete(
            "/api/carts/clear/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        cart = Cart.objects.get(user=self.user)

        self.assertEqual(
            cart.items.count(),
            0,
        )

    def test_unauthenticated_user_cannot_clear_cart(self):
        self.client.force_authenticate(user=None)

        response = self.client.delete(
            "/api/carts/clear/",
            {},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    # ------------------------------------------------------------------
    # Cart isolation
    # ------------------------------------------------------------------

    def test_user_cannot_see_another_users_cart_items(self):
        other_cart = Cart.objects.create(
            user=self.other_user,
        )

        CartItem.objects.create(
            cart=other_cart,
            product=self.product,
            quantity=3,
        )

        response = self.client.get("/api/carts/me/")

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["items"],
            [],
        )

    def test_user_cannot_update_another_users_cart_item(self):
        other_cart = Cart.objects.create(
            user=self.other_user,
        )

        CartItem.objects.create(
            cart=other_cart,
            product=self.product,
            quantity=3,
        )

        response = self.client.patch(
            "/api/carts/update-item/",
            {
                "product_id": self.product.id,
                "quantity": 5,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        item = CartItem.objects.get(
            cart=other_cart,
            product=self.product,
        )

        self.assertEqual(item.quantity, 3)

    def test_user_cannot_remove_another_users_cart_item(self):
        other_cart = Cart.objects.create(
            user=self.other_user,
        )

        CartItem.objects.create(
            cart=other_cart,
            product=self.product,
            quantity=3,
        )

        response = self.client.post(
            "/api/carts/remove-item/",
            {
                "product_id": self.product.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertTrue(
            CartItem.objects.filter(
                cart=other_cart,
                product=self.product,
            ).exists()
        )
