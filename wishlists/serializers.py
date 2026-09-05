from rest_framework import serializers

from products.models import Product
from products.serializers import ProductSerializer

from .models import Wishlist, WishlistItem


class WishlistItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = WishlistItem
        fields = (
            "id",
            "product",
            "created_at",
        )


class AddWishlistItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()

    def validate_product_id(self, value):
        if not Product.objects.filter(id=value).exists():
            raise serializers.ValidationError("Product not found.")
        return value

    def save(self):
        user = self.context["request"].user

        wishlist, _ = Wishlist.objects.get_or_create(user=user)

        product = Product.objects.get(
            id=self.validated_data["product_id"]
        )

        wishlist_item, created = WishlistItem.objects.get_or_create(
            wishlist=wishlist,
            product=product,
        )

        if not created:
            raise serializers.ValidationError(
                {
                    "product_id": "Product is already in wishlist."
                }
            )

        return wishlist_item
class RemoveWishlistItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()

    def save(self):
        wishlist = Wishlist.objects.get(
            user=self.context["request"].user
        )

        WishlistItem.objects.filter(
            wishlist=wishlist,
            product_id=self.validated_data["product_id"],
        ).delete()