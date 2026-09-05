from rest_framework import serializers

from .models import Review

class ReviewSerializer(serializers.ModelSerializer):
    user = serializers.StringRelatedField()
    user_id = serializers.IntegerField(source="user.id", read_only=True)

    class Meta:
        model = Review
        fields = (
            "id",
            "user",
            "user_id",
            "rating",
            "title",
            "comment",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

class CreateReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = (
            "rating",
            "title",
            "comment",
        )

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError(
                "Rating must be between 1 and 5."
            )
        return value

    def validate(self, attrs):
        request = self.context["request"]
        product = self.context["product"]

        if Review.objects.filter(
            product=product,
            user=request.user,
        ).exists():
            raise serializers.ValidationError(
                "You have already reviewed this product."
            )

        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        product = self.context["product"]

        return Review.objects.create(
            product=product,
            user=request.user,
            **validated_data,
        )


class UpdateReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = (
            "rating",
            "title",
            "comment",
        )

    def validate_rating(self, value):
        if not 1 <= value <= 5:
            raise serializers.ValidationError(
                "Rating must be between 1 and 5."
            )
        return value