from django.urls import path
from .views import ProductListAPIView, ProductDetailAPIView


urlpatterns = [
    path('', ProductListAPIView.as_view()),
    path('<slug:slug>/', ProductDetailAPIView.as_view()),
]