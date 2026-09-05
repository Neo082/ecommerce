from django.urls import path
from .views import ProductListAPIView, ProductDetailAPIView,CategoryListAPIView,RelatedProductsAPIView


urlpatterns = [
    path('', ProductListAPIView.as_view()),
    path("categories/", CategoryListAPIView.as_view(), name="category-list", ),
    path("<slug:slug>/",ProductDetailAPIView.as_view(),name="product-detail",),
    path("<slug:slug>/related/",RelatedProductsAPIView.as_view()),

]