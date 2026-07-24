from django.urls import path
from .views import (CartDetailAPIView , AddToCartAPIView, RemoveFromCartAPIView, ClearCartAPIView)
from .views import UpdateCartItemAPIView
urlpatterns = [
    path('add-item/', AddToCartAPIView.as_view()),
    path('remove-item/', RemoveFromCartAPIView.as_view(),name='remove-cart-item'),
    path("me/", CartDetailAPIView.as_view(), name="cart-detail"),
    path('clear/',ClearCartAPIView.as_view(),name='clear-cart'),
    path("update-item/",UpdateCartItemAPIView.as_view(),name="update-cart-item",),

    ]