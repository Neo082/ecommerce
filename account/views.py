
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import RetrieveAPIView,GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.generics import UpdateAPIView
from drf_spectacular.utils import (extend_schema,OpenApiResponse,)
from rest_framework.generics import GenericAPIView
from .serializers import RegisterSerializer,ProfileSerializer,ProfileUpdateSerializer, ChangePasswordSerializer, LogoutSerializer

@extend_schema(
    tags=["Accounts"],
    summary="Register a new user",
    description="Creates a new user account.",
    request=RegisterSerializer,
    responses={
        201: OpenApiResponse(
            description="User registered successfully.",
        ),
        400: OpenApiResponse(
            description="Validation error.",
        ),
    },
)
class RegisterAPIView(GenericAPIView):

    serializer_class = RegisterSerializer

    def post(self, request):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        return Response({"message": "User registered successfully","user_id": user.id},status=status.HTTP_201_CREATED)

@extend_schema(
    tags=["Accounts"],
    summary="Retrieve user profile",
    description="Returns the authenticated user's profile.",
    responses={
        200: ProfileSerializer,
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class ProfileAPIView(RetrieveAPIView):

    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

@extend_schema(
    tags=["Accounts"],
    summary="Update user profile",
    description="Updates the authenticated user's profile information.",
    request=ProfileUpdateSerializer,
    responses={
        200: ProfileSerializer,
        400: OpenApiResponse(
            description="Validation error.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class ProfileUpdateAPIView(UpdateAPIView):

    serializer_class = ProfileUpdateSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

@extend_schema(
    tags=["Accounts"],
    summary="Change password",
    description="Changes the authenticated user's password.",
    request=ChangePasswordSerializer,
    responses={
        200: OpenApiResponse(
            description="Password changed successfully.",
        ),
        400: OpenApiResponse(
            description="Validation error.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class ChangePasswordAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):

        serializer = self.get_serializer(data=request.data,context={'request': request})

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({'message': 'Password changed successfully'},status=status.HTTP_200_OK)


@extend_schema(
    tags=["Accounts"],
    summary="Logout",
    description="Logs out the authenticated user by blacklisting the refresh token.",
    request=LogoutSerializer,
    responses={
        200: OpenApiResponse(
            description="Logged out successfully.",
        ),
        400: OpenApiResponse(
            description="Invalid refresh token.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class LogoutAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):

        serializer = self.get_serializer(data=request.data)

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response({'message': 'Logged out successfully'},status=status.HTTP_200_OK)
