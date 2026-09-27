from django.test import TestCase, override_settings
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from .services import (
    CouponValidationError,
    validate_coupon,
)
from .models import Coupon
from rest_framework import status
from rest_framework.test import APITestCase

from account.models import User

class CouponModelTests(TestCase):

    def setUp(self):
        self.now = timezone.now()

    def create_coupon(self, **overrides):
        data = {
            "code": "WELCOME10",
            "description": "10 percent welcome discount",
            "discount_type": Coupon.DISCOUNT_PERCENTAGE,
            "discount_value": Decimal("10.00"),
            "min_order_amount": Decimal("100000.00"),
            "max_discount_amount": Decimal("50000.00"),
            "usage_limit": 100,
            "valid_from": self.now,
            "valid_until": self.now + timedelta(days=7),
            "is_active": True,
        }

        data.update(overrides)

        return Coupon.objects.create(**data)

    def test_create_percentage_coupon(self):
        coupon = self.create_coupon()

        self.assertEqual(coupon.code, "WELCOME10")
        self.assertEqual(
            coupon.discount_type,
            Coupon.DISCOUNT_PERCENTAGE,
        )
        self.assertEqual(
            coupon.discount_value,
            Decimal("10.00"),
        )
        self.assertTrue(coupon.is_active)

    def test_create_fixed_coupon(self):
        coupon = self.create_coupon(
            code="FIXED50000",
            discount_type=Coupon.DISCOUNT_FIXED,
            discount_value=Decimal("50000.00"),
        )

        self.assertEqual(
            coupon.discount_type,
            Coupon.DISCOUNT_FIXED,
        )
        self.assertEqual(
            coupon.discount_value,
            Decimal("50000.00"),
        )

    def test_used_count_defaults_to_zero(self):
        coupon = self.create_coupon()

        self.assertEqual(coupon.used_count, 0)

    def test_coupon_code_must_be_unique(self):
        self.create_coupon()

        with self.assertRaises(Exception):
            self.create_coupon()

    def test_coupon_can_have_unlimited_usage(self):
        coupon = self.create_coupon(
            code="UNLIMITED",
            usage_limit=None,
        )

        self.assertIsNone(coupon.usage_limit)

    def test_coupon_can_have_no_maximum_discount(self):
        coupon = self.create_coupon(
            code="NOMAX",
            max_discount_amount=None,
        )

        self.assertIsNone(coupon.max_discount_amount)

    def test_coupon_can_be_inactive(self):
        coupon = self.create_coupon(
            code="INACTIVE",
            is_active=False,
        )

        self.assertFalse(coupon.is_active)

    def test_coupon_has_created_and_updated_timestamps(self):
        coupon = self.create_coupon()

        self.assertIsNotNone(coupon.created_at)
        self.assertIsNotNone(coupon.updated_at)

    def test_coupon_string_representation(self):
        coupon = self.create_coupon()

        self.assertEqual(str(coupon), "WELCOME10")

class CouponValidationTests(TestCase):

    def setUp(self):
        self.now = timezone.now()

    def create_coupon(self, **overrides):
        data = {
            "code": "WELCOME10",
            "description": "10 percent welcome discount",
            "discount_type": Coupon.DISCOUNT_PERCENTAGE,
            "discount_value": Decimal("10.00"),
            "min_order_amount": Decimal("100000.00"),
            "max_discount_amount": Decimal("50000.00"),
            "usage_limit": 100,
            "valid_from": self.now - timedelta(days=1),
            "valid_until": self.now + timedelta(days=7),
            "is_active": True,
        }

        data.update(overrides)

        return Coupon.objects.create(**data)

    def test_percentage_coupon_calculates_discount(self):
        coupon = self.create_coupon()

        result = validate_coupon(
            coupon,
            Decimal("500000.00"),
        )

        self.assertEqual(
            result["discount"],
            Decimal("50000.00"),
        )

        self.assertEqual(
            result["final_amount"],
            Decimal("450000.00"),
        )

    def test_fixed_coupon_calculates_discount(self):
        coupon = self.create_coupon(
            code="FIXED50000",
            discount_type=Coupon.DISCOUNT_FIXED,
            discount_value=Decimal("50000.00"),
            max_discount_amount=None,
        )

        result = validate_coupon(
            coupon,
            Decimal("500000.00"),
        )

        self.assertEqual(
            result["discount"],
            Decimal("50000.00"),
        )

        self.assertEqual(
            result["final_amount"],
            Decimal("450000.00"),
        )

    def test_max_discount_amount_is_respected(self):
        coupon = self.create_coupon(
            discount_value=Decimal("20.00"),
            max_discount_amount=Decimal("50000.00"),
        )

        result = validate_coupon(
            coupon,
            Decimal("500000.00"),
        )

        self.assertEqual(
            result["discount"],
            Decimal("50000.00"),
        )

    def test_minimum_order_amount_is_required(self):
        coupon = self.create_coupon(
            min_order_amount=Decimal("500000.00"),
        )

        with self.assertRaises(CouponValidationError):
            validate_coupon(
                coupon,
                Decimal("400000.00"),
            )

    def test_inactive_coupon_is_rejected(self):
        coupon = self.create_coupon(
            is_active=False,
        )

        with self.assertRaises(CouponValidationError):
            validate_coupon(
                coupon,
                Decimal("500000.00"),
            )

    def test_coupon_not_started_yet_is_rejected(self):
        coupon = self.create_coupon(
            valid_from=self.now + timedelta(days=1),
        )

        with self.assertRaises(CouponValidationError):
            validate_coupon(
                coupon,
                Decimal("500000.00"),
            )

    def test_expired_coupon_is_rejected(self):
        coupon = self.create_coupon(
            valid_until=self.now - timedelta(days=1),
        )

        with self.assertRaises(CouponValidationError):
            validate_coupon(
                coupon,
                Decimal("500000.00"),
            )

    def test_usage_limit_is_enforced(self):
        coupon = self.create_coupon(
            usage_limit=10,
            used_count=10,
        )

        with self.assertRaises(CouponValidationError):
            validate_coupon(
                coupon,
                Decimal("500000.00"),
            )

    def test_discount_cannot_exceed_order_amount(self):
        coupon = self.create_coupon(
            discount_type=Coupon.DISCOUNT_FIXED,
            discount_value=Decimal("1000000.00"),
            max_discount_amount=None,
            min_order_amount=Decimal("0.00"),
        )

        result = validate_coupon(
            coupon,
            Decimal("500000.00"),
        )

        self.assertEqual(
            result["discount"],
            Decimal("500000.00"),
        )

        self.assertEqual(
            result["final_amount"],
            Decimal("0.00"),
        )

@override_settings(SECURE_SSL_REDIRECT=False)
class CouponValidateAPITests(APITestCase):

    def setUp(self):
        self.now = timezone.now()

        self.user = User.objects.create_user(
            username="couponuser",
            email="coupon@example.com",
            password="testpass123",
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.coupon = Coupon.objects.create(
            code="WELCOME10",
            description="10 percent welcome discount",
            discount_type=Coupon.DISCOUNT_PERCENTAGE,
            discount_value=Decimal("10.00"),
            min_order_amount=Decimal("100000.00"),
            max_discount_amount=Decimal("50000.00"),
            usage_limit=100,
            used_count=0,
            valid_from=self.now - timedelta(days=1),
            valid_until=self.now + timedelta(days=7),
            is_active=True,
        )

    def test_valid_coupon_returns_discount(self):
        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "WELCOME10",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["code"],
            "WELCOME10",
        )

        self.assertEqual(
            response.data["discount"],
            Decimal("50000.00"),
        )

        self.assertEqual(
            response.data["final_amount"],
            Decimal("450000.00"),
        )

    def test_coupon_code_is_case_insensitive(self):
        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "welcome10",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["code"],
            "WELCOME10",
        )

    def test_invalid_coupon_returns_400(self):
        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "NOTEXIST",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_coupon_below_minimum_order_returns_400(self):
        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "WELCOME10",
                "order_amount": "50000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_inactive_coupon_returns_400(self):
        self.coupon.is_active = False
        self.coupon.save(update_fields=["is_active"])

        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "WELCOME10",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_expired_coupon_returns_400(self):
        self.coupon.valid_until = (
            self.now - timedelta(days=1)
        )
        self.coupon.save(
            update_fields=["valid_until"]
        )

        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "WELCOME10",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_usage_limit_returns_400(self):
        self.coupon.used_count = 100
        self.coupon.save(
            update_fields=["used_count"]
        )

        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "WELCOME10",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_unauthenticated_user_cannot_validate_coupon(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/coupons/validate/",
            {
                "code": "WELCOME10",
                "order_amount": "500000.00",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
