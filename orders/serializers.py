import hashlib
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import F
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from account.models import Address
from carts.models import Cart
from coupons.models import Coupon
from coupons.services import (
    CouponValidationError,
    validate_coupon,
)
from products.models import Product

from .models import Order, OrderItem, Payment


class CreateOrderSerializer(serializers.Serializer):
    address_id = serializers.IntegerField(
        required=True,
        write_only=True,
    )
    coupon_code = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )

    def get_cart_hash(self, cart):
        data = "".join(
            f"{item.product_id}:{item.quantity}-"
            for item in (
                cart.items
                .select_related("product")
                .order_by("product_id")
            )
        )

        return hashlib.sha256(
            data.encode()
        ).hexdigest()

    def validate(self, attrs):
        user = self.context["request"].user

        address_id = attrs.get("address_id")

        try:
            address = Address.objects.get(
                id=address_id,
                user=user,
            )
        except Address.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "address_id": (
                        "Invalid delivery address."
                    )
                }
            )
        try:
            cart = user.cart
        except Cart.DoesNotExist:
            raise serializers.ValidationError(
                "Cart does not exist."
            )

        if not cart.items.exists():
            raise serializers.ValidationError(
                "Cart is empty."
            )

        coupon = None

        coupon_code = attrs.get(
            "coupon_code",
            "",
        ).strip()

        if coupon_code:
            try:
                coupon = Coupon.objects.get(
                    code__iexact=coupon_code
                )
            except Coupon.DoesNotExist:
                raise serializers.ValidationError(
                    {
                        "coupon_code": (
                            "Invalid coupon code."
                        )
                    }
                )

            subtotal = sum(
                (
                    item.product.price
                    * item.quantity
                    for item in cart.items.select_related(
                        "product"
                    )
                ),
                Decimal("0"),
            )

            try:
                validate_coupon(
                    coupon,
                    subtotal,
                    user=user,
                )
            except CouponValidationError as exc:
                raise serializers.ValidationError(
                    {
                        "coupon_code": str(exc)
                    }
                )

        attrs["cart"] = cart
        attrs["coupon"] = coupon
        attrs["address"] = address
        return attrs

    def create(self, validated_data):
        cart = validated_data["cart"]
        user = cart.user
        coupon = validated_data.get("coupon")
        address = validated_data["address"]

        with transaction.atomic():
            cart_hash = self.get_cart_hash(cart)

            existing_order = (
                Order.objects
                .filter(
                    user=user,
                    status="pending",
                    cart_snapshot_hash=cart_hash,
                )
                .first()
            )

            if existing_order:
                raise serializers.ValidationError(
                    "A pending order with the same cart "
                    "already exists."
                )

            items = list(
                cart.items
                .select_related("product")
                .order_by("product_id")
            )

            if not items:
                raise serializers.ValidationError(
                    "Cart is empty."
                )

            product_ids = [
                item.product_id
                for item in items
            ]

            locked_products = {
                product.id: product
                for product in (
                    Product.objects
                    .select_for_update()
                    .filter(
                        id__in=product_ids,
                        is_active=True,
                    )
                )
            }

            subtotal = Decimal("0")

            for item in items:
                product = locked_products.get(
                    item.product_id
                )

                if product is None:
                    raise serializers.ValidationError(
                        f"Product {item.product_id} is not available."
                    )

                if item.quantity > product.inventory:
                    raise serializers.ValidationError(
                        f"Not enough stock for {product.name}."
                    )

                subtotal += (
                    product.price
                    * item.quantity
                )

            discount_amount = Decimal("0")

            if coupon is not None:
                try:
                    coupon_result = validate_coupon(
                        coupon,
                        subtotal,
                        user=user,
                    )
                except CouponValidationError as exc:
                    raise serializers.ValidationError(
                        {
                            "coupon_code": str(exc)
                        }
                    )

                discount_amount = coupon_result[
                    "discount"
                ]

            total_price = (
                subtotal - discount_amount
            )

            if total_price < Decimal("0"):
                raise serializers.ValidationError(
                    "Order total cannot be negative."
                )

            order = Order.objects.create(
                user=user,
                status="pending",
                cart_snapshot_hash=cart_hash,
                coupon=coupon,
                discount_amount=discount_amount,
                total_price=total_price,
                shipping_recipient_name=address.recipient_name,
                shipping_phone_number=address.phone_number,
                shipping_province=address.province,
                shipping_city=address.city,
                shipping_postal_code=address.postal_code,
                shipping_address=address.address,
            )

            order_items = []

            for item in items:
                product = locked_products[
                    item.product_id
                ]

                order_items.append(
                    OrderItem(
                        order=order,
                        product=product,
                        quantity=item.quantity,
                        price=product.price,
                    )
                )

                Product.objects.filter(
                    pk=product.pk
                ).update(
                    inventory=F("inventory")
                    - item.quantity
                )

            OrderItem.objects.bulk_create(
                order_items
            )

            Payment.objects.create(
                order=order,
                amount=total_price,
                status="pending",
            )

            cart.items.all().delete()

        return order


class OrderProductSerializer(
    serializers.ModelSerializer
):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "name",
            "slug",
            "image",
        )

    def get_image(
        self,
        obj,
    ) -> Optional[str]:
        image = obj.images.first()

        if image is None:
            return None

        request = self.context.get("request")

        if request is not None:
            return request.build_absolute_uri(
                image.image.url
            )

        return image.image.url


class OrderItemSerializer(
    serializers.ModelSerializer
):
    product = OrderProductSerializer(
        read_only=True
    )

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product",
            "quantity",
            "price",
        )


class OrderListSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = Order
        fields = (
            "id",
            "status",
            "total_price",
            "created_at",
        )


class OrderDetailSerializer(
    serializers.ModelSerializer
):
    items = OrderItemSerializer(
        many=True,
        read_only=True,
    )

    shipping_address = serializers.SerializerMethodField()
    @extend_schema_field(OpenApiTypes.OBJECT)
    def get_shipping_address(self, obj):
        if not obj.shipping_address:
            return None

        return {
            "recipient_name": obj.shipping_recipient_name,
            "phone_number": obj.shipping_phone_number,
            "province": obj.shipping_province,
            "city": obj.shipping_city,
            "postal_code": obj.shipping_postal_code,
            "address": obj.shipping_address,
        }

    class Meta:
        model = Order
        fields = (
            "id",
            "status",
            "total_price",
            "discount_amount",
            "coupon",
            "created_at",
            "shipping_address",
            "items",
        )


class OrderSerializer(
    serializers.ModelSerializer
):
    user = serializers.SerializerMethodField()

    items = OrderItemSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = Order
        fields = (
            "id",
            "user",
            "total_price",
            "status",
            "created_at",
            "items",
        )

    def get_user(
        self,
        obj,
    ) -> dict:
        return {
            "id": obj.user.id,
            "username": obj.user.username,
        }


class StartPaymentSerializer(
    serializers.Serializer
):
    order_id = serializers.IntegerField()

    def validate_order_id(self, value):
        user = self.context["request"].user

        try:
            order = (
                Order.objects
                .select_related("payment")
                .get(
                    id=value,
                    user=user,
                )
            )
        except Order.DoesNotExist:
            raise serializers.ValidationError(
                "Order not found."
            )

        if order.status != "pending":
            raise serializers.ValidationError(
                "Payment can only be started for "
                "a pending order."
            )

        payment = getattr(
            order,
            "payment",
            None,
        )

        if payment is None:
            raise serializers.ValidationError(
                "Payment record not found."
            )

        if payment.status == "success":
            raise serializers.ValidationError(
                "Order has already been paid."
            )

        self.order = order

        return value


class VerifyPaymentSerializer(
    serializers.Serializer
):
    authority = serializers.CharField(
        max_length=255,
    )

    def validate_authority(self, value):
        try:
            payment = (
                Payment.objects
                .select_related(
                    "order",
                )
                .get(
                    authority=value,
                )
            )
        except Payment.DoesNotExist:
            raise serializers.ValidationError(
                "Payment not found."
            )

        request = self.context.get("request")

        if (
            request is not None
            and request.user.is_authenticated
            and payment.order.user_id
            != request.user.id
        ):
            raise serializers.ValidationError(
                "Payment not found."
            )

        self.payment = payment

        return value
