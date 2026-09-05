from django.shortcuts import get_object_or_404

from rest_framework import generics, permissions

from products.models import Product

from .models import Review
from .permissions import IsOwnerOrAdmin
from .serializers import (
    CreateReviewSerializer,
    ReviewSerializer,
    UpdateReviewSerializer,
)

class ProductReviewListCreateAPIView(generics.ListCreateAPIView):
    queryset = Review.objects.none()
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_product(self):
        slug = self.kwargs.get("slug")

        if not slug:
            return None

        return get_object_or_404(
            Product,
            slug=slug,
            is_active=True,
        )

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Review.objects.none()

        product = self.get_product()

        if product is None:
            return Review.objects.none()

        return Review.objects.filter(
            product=product,
            is_approved=True,
        ).select_related("user")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CreateReviewSerializer

        return ReviewSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()

        product = self.get_product()

        if product is not None:
            context["product"] = product

        return context

class ReviewRetrieveUpdateDestroyAPIView(
    generics.RetrieveUpdateDestroyAPIView
):
    queryset = Review.objects.select_related(
        "product",
        "user",
    )

    permission_classes = [
        permissions.IsAuthenticated,
        IsOwnerOrAdmin,
    ]

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return UpdateReviewSerializer

        return ReviewSerializer