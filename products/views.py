from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import (extend_schema,OpenApiParameter,OpenApiResponse,)
from .models import Product
from .serializers import (
    ProductSerializer,
    ProductDetailSerializer,
    CategorySerializer,
)
from .pagination import ProductPagination
from .filters import ProductFilter
from .models import Category
from rest_framework import generics
from django.db.models import Avg, Count, Q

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
        200: ProductDetailSerializer,
        404: OpenApiResponse(
            description="Product not found.",
        ),
    },
)
class ProductDetailAPIView(RetrieveAPIView):
    serializer_class = ProductDetailSerializer
    lookup_field = "slug"

    queryset = (
        Product.objects
        .filter(is_active=True)
        .select_related("category")
        .prefetch_related("images")
        .annotate(
            average_rating=Avg(
                "reviews__rating",
                filter=Q(reviews__is_approved=True),
            ),
            review_count=Count(
                "reviews",
                filter=Q(reviews__is_approved=True),
            ),
            rating_5=Count(
                "reviews",
                filter=Q(
                    reviews__is_approved=True,
                    reviews__rating=5,
                ),
            ),
            rating_4=Count(
                "reviews",
                filter=Q(
                    reviews__is_approved=True,
                    reviews__rating=4,
                ),
            ),
            rating_3=Count(
                "reviews",
                filter=Q(
                    reviews__is_approved=True,
                    reviews__rating=3,
                ),
            ),
            rating_2=Count(
                "reviews",
                filter=Q(
                    reviews__is_approved=True,
                    reviews__rating=2,
                ),
            ),
            rating_1=Count(
                "reviews",
                filter=Q(
                    reviews__is_approved=True,
                    reviews__rating=1,
                ),
            ),
        )
    )
class RelatedProductsAPIView(ListAPIView):
    queryset = Product.objects.none()
    serializer_class = ProductSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Product.objects.none()

        product_slug = self.kwargs.get("slug")

        if not product_slug:
            return Product.objects.none()

        try:
            product = (
                Product.objects
                .select_related("category")
                .get(
                    slug=product_slug,
                    is_active=True,
                )
            )
        except Product.DoesNotExist:
            return Product.objects.none()

        return (
            Product.objects
            .filter(
                category=product.category,
                is_active=True,
            )
            .exclude(id=product.id)
            .select_related("category")
            .prefetch_related("images")
            [:4]
        )
class CategoryListAPIView(generics.ListAPIView):
    queryset = Category.objects.order_by("name")
    serializer_class = CategorySerializer