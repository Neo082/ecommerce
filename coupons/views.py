from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .serializers import CouponValidateSerializer


class CouponValidateView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CouponValidateSerializer

    def post(self, request):
        serializer = self.get_serializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        return Response(serializer.data)