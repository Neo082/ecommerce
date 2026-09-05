from rest_framework import serializers
from .models import Product, ProductImage, Category
from django.db.models import Avg
from typing import Dict
class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['image']

class ProductSerializer(serializers.ModelSerializer):
    images = ProductImageSerializer(many=True, read_only=True)
    category = serializers.StringRelatedField()
    class Meta:
        model = Product
        fields = ['id', 'name', 'slug', 'description', 'price', 'inventory', 'category', 'images']

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
        )

class ProductDetailSerializer(ProductSerializer):
    average_rating = serializers.SerializerMethodField()
    review_count = serializers.IntegerField(read_only=True)
    rating_distribution = serializers.SerializerMethodField()

    class Meta(ProductSerializer.Meta):
        fields = ProductSerializer.Meta.fields + [
            "average_rating",
            "review_count",
            "rating_distribution",
        ]

    def get_average_rating(self, obj) -> float:
        if obj.average_rating is None:
            return 0.0

        return round(float(obj.average_rating), 1)

    def get_rating_distribution(self, obj) -> Dict[str, int]:
        return {
            "5": obj.rating_5,
            "4": obj.rating_4,
            "3": obj.rating_3,
            "2": obj.rating_2,
            "1": obj.rating_1,
        }