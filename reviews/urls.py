from django.urls import path

from .views import (
    ProductReviewListCreateAPIView,
    ReviewRetrieveUpdateDestroyAPIView,
)

urlpatterns = [
    path(
        "products/<slug:slug>/reviews/",
        ProductReviewListCreateAPIView.as_view(),
        name="product-reviews",
    ),
    path(
        "reviews/<int:pk>/",
        ReviewRetrieveUpdateDestroyAPIView.as_view(),
        name="review-detail",
    ),
]