from rest_framework.generics import RetrieveAPIView,GenericAPIView
from.models import Cart
from .serializers import CartSerializer,AddToCartSerializer, RemoveFromCartSerializer,ClearCartSerializer
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import (extend_schema,OpenApiResponse,)
# Create your views here.
@extend_schema(
    tags=["Cart"],
    summary="Retrieve my cart",
    description="Returns the authenticated user's shopping cart and its items.",
    responses={
        200: CartSerializer,
    },
)
class CartDetailAPIView(RetrieveAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        cart, created = Cart.objects.get_or_create(user=self.request.user)
        return cart

@extend_schema(
    tags=["Cart"],
    summary="Add product to cart",
    description="Adds a product to the authenticated user's shopping cart.",
    request=AddToCartSerializer,
    responses={
        201: OpenApiResponse(
            description="Product added to cart successfully.",
        ),
        400: OpenApiResponse(
            description="Validation error.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class AddToCartAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = AddToCartSerializer

    def post(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)

        cart_item = serializer.save()

        return Response(
            {
                'message': 'Product added successfully',
                'cart_item_id': cart_item.id,
            },
            status=status.HTTP_201_CREATED
        )

@extend_schema(
    tags=["Cart"],
    summary="Remove product from cart",
    description="Removes a product from the authenticated user's shopping cart.",
    request=RemoveFromCartSerializer,
    responses={
        200: OpenApiResponse(
            description="Product removed successfully.",
        ),
        400: OpenApiResponse(
            description="Validation error.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class RemoveFromCartAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = RemoveFromCartSerializer

    def delete(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {'message': 'Product removed successfully'},
            status=status.HTTP_200_OK
        )

@extend_schema(
    tags=["Cart"],
    summary="Clear cart",
    description="Removes all products from the authenticated user's shopping cart.",
    request=ClearCartSerializer,
    responses={
        200: OpenApiResponse(
            description="Cart cleared successfully.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class ClearCartAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = ClearCartSerializer

    def delete(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {'message': 'Cart cleared successfully'},
            status=status.HTTP_200_OK
        )
