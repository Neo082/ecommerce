from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import (extend_schema,OpenApiParameter,OpenApiResponse,)
from .models import Product
from .serializers import ProductSerializer
from .pagination import ProductPagination
from .filters import ProductFilter

@extend_schema(
    tags=["Products"],
    summary="List products",
    description=(
        "Returns a paginated list of active products. "
        "Supports filtering, searching and ordering."
    ),
    parameters=[
        OpenApiParameter(
            name="search",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Search by product name or description.",
        ),
        OpenApiParameter(
            name="ordering",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Sort results by: price, created_at or name.",
        ),
        OpenApiParameter(
            name="page",
            type=int,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Page number.",
        ),
        OpenApiParameter(
            name="category",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Filter products by category slug.",
        ),
        OpenApiParameter(
            name="min_price",
            type=float,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Minimum product price.",
        ),
        OpenApiParameter(
            name="max_price",
            type=float,
            location=OpenApiParameter.QUERY,
            required=False,
            description="Maximum product price.",
        ),
    ],
    responses={
        200: ProductSerializer(many=True),
    },
)
class ProductListAPIView(ListAPIView):
    queryset = Product.objects.filter(is_active=True).select_related('category').prefetch_related('images')
    serializer_class = ProductSerializer
    pagination_class = ProductPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = ProductFilter
    search_fields = ['name', 'description']
    ordering_fields = ['price', 'created_at', 'name']
    ordering = ['-created_at']

@extend_schema(
    tags=["Products"],
    summary="Retrieve product",
    description="Returns the details of an active product using its slug.",
    responses={
        200: ProductSerializer,
        404: OpenApiResponse(
            description="Product not found.",
        ),
    },
)
class ProductDetailAPIView(RetrieveAPIView):
    queryset = Product.objects.filter(is_active=True).select_related('category').prefetch_related('images')
    serializer_class = ProductSerializer
    lookup_field = 'slug'

    ordering = ['-created_at']
