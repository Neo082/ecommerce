from decimal import Decimal
from datetime import timedelta

from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from account.models import User
from coupons.models import Coupon, CouponUsage


class CouponUsageModelTests(TestCase):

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

    def test_coupon_usage_can_be_created(self):
        usage = CouponUsage.objects.create(
            coupon=self.coupon,
            user=self.user,
        )

        self.assertEqual(
            usage.coupon,
            self.coupon,
        )

        self.assertEqual(
            usage.user,
            self.user,
        )

    def test_same_user_cannot_use_same_coupon_twice(self):
        CouponUsage.objects.create(
            coupon=self.coupon,
            user=self.user,
        )

        with self.assertRaises(IntegrityError):
            CouponUsage.objects.create(
                coupon=self.coupon,
                user=self.user,
            )

    def test_different_users_can_use_same_coupon(self):
        second_user = User.objects.create_user(
            email="second@example.com",
            username="seconduser",
            phone_number="09123456780",
            password="test12345",
        )

        first_usage = CouponUsage.objects.create(
            coupon=self.coupon,
            user=self.user,
        )

        second_usage = CouponUsage.objects.create(
            coupon=self.coupon,
            user=second_user,
        )

        self.assertEqual(
            first_usage.coupon,
            self.coupon,
        )

        self.assertEqual(
            second_usage.coupon,
            self.coupon,
        )

        self.assertEqual(
            CouponUsage.objects.filter(
                coupon=self.coupon
            ).count(),
            2,
        )

    def test_coupon_usage_has_created_timestamp(self):
        usage = CouponUsage.objects.create(
            coupon=self.coupon,
            user=self.user,
        )

        self.assertIsNotNone(
            usage.used_at
        )