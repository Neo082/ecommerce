from decimal import Decimal
from unittest.mock import MagicMock, patch
from orders.models import Order, OrderItem, Payment
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from products.models import Category, Product
from django.test import override_settings

User = get_user_model()

@override_settings(SECURE_SSL_REDIRECT=False)
class StartPaymentAPITest(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="password123",
        )

        self.client.force_authenticate(self.user)

        self.order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100000"),
            status=Order.STATUS_PENDING,
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=self.order.total_price,
            status="pending",
        )


    @patch("orders.views.GatewayFactory.create")
    def test_start_payment_success(self, mock_create_gateway):
        mock_gateway = MagicMock()

        mock_gateway.request_payment.return_value = {
            "success": True,
            "authority": "MOCK123",
            "payment_url": "https://mock-gateway/pay/MOCK123",
        }

        mock_create_gateway.return_value = mock_gateway

        response = self.client.post(
            "/api/orders/payments/start/",
            {
                "order_id": self.order.id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.payment.refresh_from_db()

        self.assertEqual(response.data["payment_id"], self.payment.id)
        self.assertEqual(response.data["authority"], "MOCK123")
        self.assertEqual(
            response.data["payment_url"],
            "https://mock-gateway/pay/MOCK123",
        )

        self.assertEqual(self.payment.authority, "MOCK123")

        mock_gateway.request_payment.assert_called_once_with(self.payment)

    def test_start_payment_requires_authentication(self):

        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/orders/payments/start/",
            {
                "order_id": self.order.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_start_payment_order_not_found(self):

        response = self.client.post(
            "/api/orders/payments/start/",
            {
                "order_id": 999999,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("order_id", response.data)

    @patch("orders.views.GatewayFactory.create")
    def test_start_payment_gateway_failure(self, mock_create_gateway):
        mock_gateway = MagicMock()

        mock_gateway.request_payment.return_value = {
            "success": False,
            "code": -1,
            "message": "Gateway error",
        }

        mock_create_gateway.return_value = mock_gateway

        response = self.client.post(
            "/api/orders/payments/start/",
            {
                "order_id": self.order.id,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("detail", response.data)

        self.payment.refresh_from_db()

        self.assertIsNone(self.payment.authority)

        mock_gateway.request_payment.assert_called_once_with(self.payment)


@override_settings(SECURE_SSL_REDIRECT=False)
class VerifyPaymentAPITest(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="password123",
        )

        self.client.force_authenticate(self.user)

        self.order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100000"),
            status=Order.STATUS_PENDING,
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=self.order.total_price,
            status="pending",
            authority="MOCK123",
        )

    @patch("orders.views.GatewayFactory.create")
    def test_verify_payment_gateway_failure_cancels_order_and_restores_inventory(
        self,
        mock_create_gateway,
    ):
        category = Category.objects.create(
            name="Electronics",
            slug="electronics",
        )

        product = Product.objects.create(
            category=category,
            name="Laptop",
            slug="laptop",
            description="Test product",
            price=Decimal("100000.00"),
            inventory=8,
            is_active=True,
        )

        OrderItem.objects.create(
            order=self.order,
            product=product,
            quantity=2,
            price=product.price,
        )

        mock_gateway = MagicMock()
        mock_gateway.verify_payment.return_value = {
            "success": False,
            "code": -1,
            "message": "Verification failed",
        }

        mock_create_gateway.return_value = mock_gateway

        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "OK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/failed",
            response["Location"],
        )

        self.assertIn(
            "reason=verification_failed",
            response["Location"],
        )

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        product.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

        self.assertEqual(
            product.inventory,
            10,
        )

        mock_gateway.verify_payment.assert_called_once()

    @patch("orders.views.GatewayFactory.create")
    def test_verify_payment_success(self, mock_create_gateway):
        mock_gateway = MagicMock()

        mock_gateway.verify_payment.return_value = {
            "success": True,
            "ref_id": "987654321",
        }

        mock_create_gateway.return_value = mock_gateway

        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "OK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/success",
            response["Location"],
        )

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "success",
        )

        self.assertEqual(
            self.payment.ref_id,
            "987654321",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_PAID,
        )

        self.assertIn(
            f"order={self.order.id}",
            response["Location"],
        )

        self.assertIn(
            f"ref={self.payment.ref_id}",
            response["Location"],
        )

        mock_gateway.verify_payment.assert_called_once()

    def test_verify_payment_invalid_authority(self):
        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "INVALID123",
                "Status": "OK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn("authority", response.data)

    def test_verify_payment_cancelled(self):
        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "NOK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/failed",
            response["Location"],
        )

        self.assertIn(
            "reason=cancelled",
            response["Location"],
        )



    def test_verify_payment_missing_authority(self):
        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Status": "OK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            response.data["detail"],
            "Authority is required.",
        )
    def test_verify_payment_already_verified(self):
        self.payment.status = "success"
        self.payment.save()

        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "OK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["detail"],
            "Payment already verified",
        )
    @patch("orders.views.GatewayFactory.create")
    def test_verify_payment_gateway_failure(self, mock_create_gateway):
        mock_gateway = MagicMock()

        mock_gateway.verify_payment.return_value = {
            "success": False,
            "code": -1,
            "message": "Verification failed",
        }

        mock_create_gateway.return_value = mock_gateway

        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "OK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/failed",
            response["Location"],
        )

        self.assertIn(
            "reason=verification_failed",
            response["Location"],
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/failed",
            response["Location"],
        )

        self.assertIn(
            "reason=verification_failed",
            response["Location"],
        )

        self.payment.refresh_from_db()

        self.assertEqual(self.payment.status, "failed")

        mock_gateway.verify_payment.assert_called_once()

    def test_verify_payment_nok_does_not_downgrade_successful_payment(self):
        self.payment.status = "success"
        self.payment.ref_id = "987654321"
        self.payment.save(
            update_fields=["status", "ref_id"]
        )

        self.order.status = Order.STATUS_PAID
        self.order.save(update_fields=["status"])

        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "NOK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/success",
            response["Location"],
        )

        self.assertIn(
            f"order={self.order.id}",
            response["Location"],
        )

        self.assertIn(
            "ref=987654321",
            response["Location"],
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

    def test_verify_payment_nok_fails_pending_payment_and_cancels_order(self):
        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "NOK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/failed",
            response["Location"],
        )

        self.assertIn(
            "reason=cancelled",
            response["Location"],
        )

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

    @patch("orders.views.GatewayFactory.create")
    def test_verify_payment_nok_does_not_call_gateway(
            self,
            mock_create_gateway,
    ):
        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "NOK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        self.assertIn(
            "/payment/failed",
            response["Location"],
        )

        self.assertIn(
            "reason=cancelled",
            response["Location"],
        )

        mock_create_gateway.assert_not_called()

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

    def test_verify_payment_nok_invalid_authority_does_not_change_payment(self):
        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "INVALID-AUTHORITY",
                "Status": "NOK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            response.data["detail"],
            "Payment not found.",
        )

        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "pending",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_PENDING,
        )

    def test_verify_payment_nok_restores_inventory(self):
        category = Category.objects.create(
            name="Test Category",
            slug="test-category",
        )

        product = Product.objects.create(
            name="Test Product",
            slug="test-product",
            description="Test product",
            price=Decimal("50000"),
            inventory=7,
            category=category,
            is_active=True,
        )

        OrderItem.objects.create(
            order=self.order,
            product=product,
            quantity=3,
            price=product.price,
        )

        product.inventory = 4
        product.save(update_fields=["inventory"])

        response = self.client.get(
            "/api/orders/payments/verify/",
            {
                "Authority": "MOCK123",
                "Status": "NOK",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_302_FOUND,
        )

        product.refresh_from_db()
        self.payment.refresh_from_db()
        self.order.refresh_from_db()

        self.assertEqual(product.inventory, 7)

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            self.order.status,
            Order.STATUS_CANCELLED,
        )

@override_settings(SECURE_SSL_REDIRECT=False)
class FailPaymentAPITest(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="password123",
        )

        self.client.force_authenticate(self.user)

        self.order = Order.objects.create(
            user=self.user,
            total_price=Decimal("100000"),
            status=Order.STATUS_PENDING,
        )

        self.payment = Payment.objects.create(
            order=self.order,
            amount=self.order.total_price,
            status="pending",
            authority="MOCK123",
        )

    def test_fail_payment_success(self):
        response = self.client.post(
            "/api/orders/payments/fail/",
            {
                "authority": "MOCK123",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.payment.refresh_from_db()

        self.assertEqual(
            self.payment.status,
            "failed",
        )

        self.assertEqual(
            response.data["detail"],
            "Payment failed",
        )

    def test_fail_payment_already_failed(self):
        self.payment.status = "failed"
        self.payment.save()

        response = self.client.post(
            "/api/orders/payments/fail/",
                {
                    "authority": "MOCK123",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            response.data["detail"],
            "Payment already failed",
        )

    def test_fail_payment_successful_payment(self):
        self.payment.status = "success"
        self.payment.save()

        response = self.client.post(
            "/api/orders/payments/fail/",
            {
                "authority": "MOCK123",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertEqual(
            response.data["detail"],
            "Successful payment cannot be failed",
        )
    def test_fail_payment_invalid_authority(self):
        response = self.client.post(
            "/api/orders/payments/fail/",
            {
                "authority": "INVALID123",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.assertIn(
            "authority",
            response.data,
        )

    def test_fail_payment_requires_authentication(self):
        self.client.force_authenticate(None)

        response = self.client.post(
            "/api/orders/payments/fail/",
            {
                "authority": "MOCK123",
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
