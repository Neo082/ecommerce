from rest_framework import serializers
from .models import Cart, CartItem
from products.models import Product
from decimal import Decimal
from products.serializers import ProductSerializer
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
        fields = ['id', 'user', 'items', 'total_price']

    def get_total_price(self, obj) -> Decimal:
        total = 0
        for item in obj.items.all():
            total += item.product.price * item.quantity
        return total
class AddToCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)

    def save(self):
        user = self.context['request'].user

        cart, created = Cart.objects.get_or_create(user=user)

        product = self.validated_data['product']
        quantity = self.validated_data['quantity']

        cart_item, created = CartItem.objects.get_or_create(
            cart=cart,
            product=product,
            defaults={'quantity': quantity}
        )

        if not created:
            cart_item.quantity += quantity
            cart_item.save()

        return cart_item

    def validate(self, attrs):

        try:
            product = Product.objects.get(id=attrs['product_id'])
        except Product.DoesNotExist:
            raise serializers.ValidationError(
                {'product_id': 'Product does not exist'}
            )

        attrs['product'] = product
        return attrs

class RemoveFromCartSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()

    def validate(self, attrs):

        user = self.context['request'].user
        try:
            cart = user.cart
        except Cart.DoesNotExist:
            raise serializers.ValidationError('Cart does not exist')

        try:
            product = Product.objects.get(id=attrs['product_id'])
        except Product.DoesNotExist:
            raise serializers.ValidationError({'product_id': 'Product does not exist'})

        try:
            cart_item = CartItem.objects.get(cart=cart,product=product)
        except CartItem.DoesNotExist:
            raise serializers.ValidationError('This product is not in the cart')

        attrs['cart_item'] = cart_item
        return attrs

    def save(self):

        cart_item = self.validated_data["cart_item"]
        cart_item.delete()

        return None

class ClearCartSerializer(serializers.Serializer):

    def validate(self, attrs):
        user = self.context['request'].user
        try:
            cart = user.cart
        except Cart.DoesNotExist:
            raise serializers.ValidationError('Cart does not exist' )

        attrs['cart'] = cart
        return attrs

    def save(self):

        cart = self.validated_data['cart']
        cart.items.all().delete()
        return cart

class UpdateCartItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)