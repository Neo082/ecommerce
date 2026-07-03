from django.urls import path
from .views import (CartDetailAPIView , AddToCartAPIView, RemoveFromCartAPIView, ClearCartAPIView)

urlpatterns = [
    path('add-item/', AddToCartAPIView.as_view()),
    path(
        'cart/remove-item/', RemoveFromCartAPIView.as_view(),name='remove-cart-item'),
    path('cart/me/',CartDetailAPIView.as_view(),name='cart-detail'),
    path('cart/clear/',ClearCartAPIView.as_view(),name='clear-cart'),

    ]