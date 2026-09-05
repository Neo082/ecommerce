
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import RetrieveAPIView,GenericAPIView,ListCreateAPIView,RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from rest_framework.generics import UpdateAPIView
from drf_spectacular.utils import (extend_schema,OpenApiResponse,)
from rest_framework.generics import GenericAPIView
from .serializers import RegisterSerializer,ProfileSerializer,ProfileUpdateSerializer, ChangePasswordSerializer, LogoutSerializer, AddressSerializer
from .models import Address
from MyFirstProject.throttles import (
    RegisterRateThrottle,
    ChangePasswordRateThrottle,
)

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
    throttle_classes = [RegisterRateThrottle]

    def post(self, request):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()

        return Response(
            {
                "message": "User registered successfully",
                "user_id": user.id,
            },
            status=status.HTTP_201_CREATED,
        )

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
    throttle_classes = [ChangePasswordRateThrottle]

    def post(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={'request': request},
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {'message': 'Password changed successfully'},
            status=status.HTTP_200_OK,
        )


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

class AddressListCreateAPIView(ListCreateAPIView):

    queryset = Address.objects.none()
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Address.objects.none()

        return Address.objects.filter(
            user=self.request.user
        ).order_by('-is_default', '-created_at')

    def perform_create(self, serializer):
        is_default = serializer.validated_data.get('is_default', False)

        if is_default:
            Address.objects.filter(
                user=self.request.user,
                is_default=True
            ).update(is_default=False)

        serializer.save(user=self.request.user)


class AddressDetailAPIView(RetrieveUpdateDestroyAPIView):

    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(
            user=self.request.user
        )

    def perform_update(self, serializer):
        is_default = serializer.validated_data.get(
            'is_default',
            serializer.instance.is_default
        )

        if is_default:
            Address.objects.filter(
                user=self.request.user,
                is_default=True
            ).exclude(
                pk=serializer.instance.pk
            ).update(is_default=False)

        serializer.save()