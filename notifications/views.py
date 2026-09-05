from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Notification
from .serializers import (
    NotificationSerializer,
    NotificationUnreadCountSerializer,
    NotificationUpdatedCountSerializer,
)


class NotificationListView(generics.ListAPIView):
    queryset = Notification.objects.none()
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()

        return Notification.objects.filter(
            user=self.request.user
        )


class NotificationUnreadCountView(generics.GenericAPIView):
    serializer_class = NotificationUnreadCountSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(
            user=request.user,
            is_read=False,
        ).count()

        return Response(
            {"count": count},
            status=status.HTTP_200_OK,
        )


class NotificationMarkAsReadView(generics.GenericAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        try:
            notification = Notification.objects.get(
                pk=pk,
                user=request.user,
            )
        except Notification.DoesNotExist:
            return Response(
                {"detail": "Notification not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not notification.is_read:
            notification.is_read = True
            notification.save(update_fields=["is_read", "updated_at"])

        return Response(
            self.get_serializer(notification).data,
            status=status.HTTP_200_OK,
        )


class NotificationMarkAllAsReadView(generics.GenericAPIView):
    serializer_class = NotificationUpdatedCountSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated_count = Notification.objects.filter(
            user=request.user,
            is_read=False,
        ).update(is_read=True)

        return Response(
            {"updated_count": updated_count},
            status=status.HTTP_200_OK,
        )
