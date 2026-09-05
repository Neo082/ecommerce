from decimal import Decimal

from rest_framework import serializers

from .models import Coupon
from .services import CouponValidationError, validate_coupon


class CouponValidateSerializer(serializers.Serializer):
    code = serializers.CharField(
        max_length=50,
    )

    order_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.00"),
    )

    def validate(self, attrs):
        code = attrs["code"].strip().upper()
        order_amount = attrs["order_amount"]

        try:
            coupon = Coupon.objects.get(code=code)
        except Coupon.DoesNotExist:
            raise serializers.ValidationError(
                {"code": "Invalid coupon code."}
            )

        try:
            result = validate_coupon(
                coupon,
                order_amount,
            )
        except CouponValidationError as exc:
            raise serializers.ValidationError(
                {"code": str(exc)}
            )

        attrs["coupon"] = coupon
        attrs["discount"] = result["discount"]
        attrs["final_amount"] = result["final_amount"]

        return attrs

    def to_representation(self, instance):
        return {
            "code": instance["coupon"].code,
            "discount": instance["discount"],
            "final_amount": instance["final_amount"],
        }