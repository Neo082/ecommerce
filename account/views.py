
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import RetrieveAPIView,GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.generics import UpdateAPIView
from drf_spectacular.utils import extend_schema

from .serializers import RegisterSerializer,ProfileSerializer,ProfileUpdateSerializer, ChangePasswordSerializer, LogoutSerializer
from drf_spectacular.utils import extend_schema
@extend_schema(
    tags=["Accounts"],
    summary="Register new user",
    description="Create a new user account",
)
class RegisterAPIView(GenericAPIView):

    serializer_class = RegisterSerializer

    def post(self, request):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        return Response({"message": "User registered successfully","user_id": user.id},status=status.HTTP_201_CREATED)

class ProfileAPIView(RetrieveAPIView):

    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

class ProfileUpdateAPIView(UpdateAPIView):

    serializer_class = ProfileUpdateSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

class ChangePasswordAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):

        serializer = self.get_serializer(data=request.data,context={'request': request})

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({'message': 'Password changed successfully'},status=status.HTTP_200_OK)

from rest_framework.generics import GenericAPIView

class LogoutAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):

        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({'message': 'Logged out successfully'},status=status.HTTP_200_OK)