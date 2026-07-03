from rest_framework.generics import RetrieveAPIView,GenericAPIView
from.models import Cart
from .serializers import CartSerializer,AddToCartSerializer, RemoveFromCartSerializer,ClearCartSerializer
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema
# Create your views here.

class CartDetailAPIView(RetrieveAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        cart, created = Cart.objects.get_or_create(user=self.request.user)
        return cart
@extend_schema(
    tags=["Cart"],
    summary="Add product to cart",
    description="Add a product to authenticated user's cart",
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
