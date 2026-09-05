from django.urls import path

from .views import (
    WishlistDetailAPIView,
    AddWishlistAPIView,
    RemoveWishlistAPIView,
)

urlpatterns = [
    path(
        "me/",
        WishlistDetailAPIView.as_view(),
        name="wishlist-detail",
    ),
    path(
        "add-item/",
        AddWishlistAPIView.as_view(),
        name="wishlist-add",
    ),
    path(
        "remove-item/",
        RemoveWishlistAPIView.as_view(),
        name="wishlist-remove",
    ),
]