from decimal import Decimal
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from account.models import User
from coupons.models import Coupon, CouponUsage
from coupons.services import (
    CouponValidationError,
    validate_coupon,
)


class CouponServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="user@example.com",
            username="testuser",
            phone_number="09123456789",
            password="test12345",
        )

        now = timezone.now()

        self.coupon = Coupon.objects.create(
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

    def test_valid_coupon_is_accepted_for_user(self):
        result = validate_coupon(
            self.coupon,
            Decimal("100000"),
            user=self.user,
        )

        self.assertEqual(
            result["discount"],
            Decimal("10000"),
        )

        self.assertEqual(
            result["final_amount"],
            Decimal("90000"),
        )

    def test_coupon_is_rejected_if_user_already_used_it(self):
        CouponUsage.objects.create(
            coupon=self.coupon,
            user=self.user,
        )

        with self.assertRaises(
            CouponValidationError
        ) as context:
            validate_coupon(
                self.coupon,
                Decimal("100000"),
                user=self.user,
            )

        self.assertEqual(
            str(context.exception),
            "You have already used this coupon.",
        )

    def test_same_coupon_is_valid_for_different_user(self):
        second_user = User.objects.create_user(
            email="second@example.com",
            username="seconduser",
            phone_number="09123456780",
            password="test12345",
        )

        CouponUsage.objects.create(
            coupon=self.coupon,
            user=self.user,
        )

        result = validate_coupon(
            self.coupon,
            Decimal("100000"),
            user=second_user,
        )

        self.assertEqual(
            result["discount"],
            Decimal("10000"),
        )

        self.assertEqual(
            result["final_amount"],
            Decimal("90000"),
        )