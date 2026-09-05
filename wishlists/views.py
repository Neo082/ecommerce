from rest_framework import status
from rest_framework.generics import GenericAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiResponse

from .models import Wishlist, WishlistItem
from .serializers import (
    WishlistItemSerializer,
    AddWishlistItemSerializer,
    RemoveWishlistItemSerializer,
)

@extend_schema(
    tags=["Wishlist"],
    summary="Retrieve my wishlist",
    description="Returns the authenticated user's wishlist.",
    responses={
        200: WishlistItemSerializer(many=True),
    },
)
class WishlistDetailAPIView(RetrieveAPIView):

    queryset = Wishlist.objects.none()
    permission_classes = [IsAuthenticated]
    serializer_class = WishlistItemSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Wishlist.objects.none()

        return Wishlist.objects.filter(
            user=self.request.user
        )

    def get_object(self):
        wishlist, _ = Wishlist.objects.get_or_create(
            user=self.request.user
        )
        return wishlist

    def retrieve(self, request, *args, **kwargs):
        wishlist = self.get_object()

        serializer = WishlistItemSerializer(
            wishlist.items.select_related("product"),
            many=True,
            context={"request": request},
        )

        return Response(serializer.data)

@extend_schema(
    tags=["Wishlist"],
    summary="Add product to wishlist",
    request=AddWishlistItemSerializer,
    responses={
        201: OpenApiResponse(
            description="Product added successfully.",
        ),
    },
)
class AddWishlistAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = AddWishlistItemSerializer

    def post(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        wishlist_item = serializer.save()

        return Response(
            {
                "message": "Product added successfully.",
                "wishlist_item_id": wishlist_item.id,
            },
            status=status.HTTP_201_CREATED,
        )

@extend_schema(
    tags=["Wishlist"],
    summary="Remove product from wishlist",
    request=RemoveWishlistItemSerializer,
)
class RemoveWishlistAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = RemoveWishlistItemSerializer

    def post(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "message": "Product removed successfully."
            },
            status=status.HTTP_200_OK,
        )