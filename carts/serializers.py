
from decimal import Decimal

from rest_framework import serializers

from products.models import Product
from products.serializers import ProductSerializer

from .models import Cart, CartItem


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = CartItem
        fields = [
            "id",
            "product",
            "quantity",
        ]


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = [
            "id",
            "user",
            "items",
            "total_price",
        ]
        read_only_fields = [
            "id",
            "user",
            "items",
            "total_price",
        ]

    def get_total_price(self, obj) -> Decimal:
        total = 0

        for item in obj.items.all():
            total += item.product.price * item.quantity

        return total


class AddToCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        try:
            product = Product.objects.get(
                id=attrs["product_id"]
            )
        except Product.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "product_id": "Product does not exist"
                }
            )

        if not product.is_active:
            raise serializers.ValidationError(
                {
                    "product_id": "This product is not available."
                }
            )

        if attrs["quantity"] > product.inventory:
            raise serializers.ValidationError(
                {
                    "quantity": "Not enough inventory."
                }
            )

        attrs["product"] = product

        return attrs

    def save(self):
        user = self.context["request"].user

        cart, created = Cart.objects.get_or_create(
            user=user
        )

        product = self.validated_data["product"]
        quantity = self.validated_data["quantity"]

        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={
                "quantity": quantity
            },
        )

        if not created:
            new_quantity = cart_item.quantity + quantity

            if new_quantity > product.inventory:
                raise serializers.ValidationError(
                    {
                        "quantity": "Not enough inventory."
                    }
                )

            cart_item.quantity = new_quantity
            cart_item.save(update_fields=["quantity"])

        return cart_item


class RemoveFromCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()

    def validate(self, attrs):
        user = self.context["request"].user

        try:
            cart = user.cart
        except Cart.DoesNotExist:
            raise serializers.ValidationError(
                "Cart does not exist"
            )

        try:
            product = Product.objects.get(
                id=attrs["product_id"]
            )
        except Product.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "product_id": "Product does not exist"
                }
            )

        try:
            cart_item = CartItem.objects.get(
                cart=cart,
                product=product,
            )
        except CartItem.DoesNotExist:
            raise serializers.ValidationError(
                "This product is not in the cart"
            )

        attrs["cart_item"] = cart_item

        return attrs

    def save(self):
        cart_item = self.validated_data["cart_item"]

        cart_item.delete()

        return None


class ClearCartSerializer(serializers.Serializer):

    def validate(self, attrs):
        user = self.context["request"].user

        try:
            cart = user.cart
        except Cart.DoesNotExist:
            raise serializers.ValidationError(
                "Cart does not exist"
            )

        attrs["cart"] = cart

        return attrs

    def save(self):
        cart = self.validated_data["cart"]

        cart.items.all().delete()

        return cart


class UpdateCartItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)