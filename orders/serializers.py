from rest_framework import serializers
from carts.models import Cart
from django.db import transaction
from .models import Order, OrderItem,Payment
import hashlib
from django.db.models import F
from products.models import Product
import logging

logger = logging.getLogger('shop')



class CreateOrderSerializer(serializers.Serializer):
    def get_cart_hash(self, cart):
        data = ""
        for item in cart.items.select_related('product').order_by('product_id'):
            data += f"{item.product_id}:{item.quantity}-"
        return hashlib.sha256(data.encode()).hexdigest()
    def validate(self, attrs):
        user = self.context['request'].user
        try:
            cart = user.cart
        except Cart.DoesNotExist:
            raise serializers.ValidationError('Cart does not exist')
        if not cart.items.exists():
            raise serializers.ValidationError('Cart is empty')
        attrs['cart'] = cart
        return attrs
    def save(self):
        cart = self.validated_data['cart']
        user = cart.user

        with transaction.atomic():

            cart_hash = self.get_cart_hash(cart)

            if Order.objects.filter(
                user=user,
                cart_snapshot_hash=cart_hash
            ).exists():
                raise serializers.ValidationError(
                    "Order already created from this cart"
                )

            items = list(
                cart.items.select_related('product')
            )
            product_ids = [item.product_id for item in items]

            locked_products = {
                product.id: product
                for product in Product.objects.select_for_update().filter(
                    id__in=product_ids
                )
            }

            total_price = 0

            for item in items:

                product = locked_products[item.product_id]

                if item.quantity > product.inventory:
                    raise serializers.ValidationError(
                        f"Not enough stock for {product.name}"
                    )

            order = Order.objects.create(
                user=user,
                status='pending',
                cart_snapshot_hash=cart_hash
            )

            order_items = []

            for item in items:
                product = locked_products[item.product_id]

                order_items.append(
                    OrderItem(
                        order=order,
                        product=product,
                        quantity=item.quantity,
                        price=product.price
                    )
                )

                Product.objects.filter(
                    pk=product.id
                ).update(
                    inventory=F('inventory') - item.quantity
                )

                total_price += (
                        product.price * item.quantity
                )

            OrderItem.objects.bulk_create(order_items)

            order.total_price = total_price
            order.save(update_fields=['total_price'])


            Payment.objects.create(order=order,amount=total_price,status='pending')
            logger.info(f"Order {order.id} created by user {user.id}")
            cart.items.all().delete()
        return order

class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source='product.name',
        read_only=True
    )

    class Meta:
        model = OrderItem
        fields = [
            'id',
            'product',
            'product_name',
            'quantity',
            'price',
        ]
class OrderSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()

    def get_user(self, obj) -> dict:
        return {
            "id": obj.user.id,
            "username": obj.user.username
        }
    items = OrderItemSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Order
        fields = ['id','user','total_price','status','created_at','items',]

class StartPaymentSerializer(serializers.Serializer):

    order_id = serializers.IntegerField()
    def validate_order_id(self, value):
        user = self.context['request'].user
        try:
            order = Order.objects.get(id=value,user=user)
        except Order.DoesNotExist:
            raise serializers.ValidationError("Order not found")
        self.order = order
        return value

class VerifyPaymentSerializer(serializers.Serializer):

    authority = serializers.CharField(max_length=255)

    def validate_authority(self, value):
        try:
            payment = (
                Payment.objects
                .select_related("order")
                .get(authority=value)
            )
        except Payment.DoesNotExist:
            raise serializers.ValidationError("Payment not found")

        self.payment = payment

        return value
