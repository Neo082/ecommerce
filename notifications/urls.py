from django.urls import path

from .views import (
    NotificationListView,
    NotificationMarkAllAsReadView,
    NotificationMarkAsReadView,
    NotificationUnreadCountView,
)

app_name = "notifications"

urlpatterns = [
    path(
        "",
        NotificationListView.as_view(),
        name="notification-list",
    ),
    path(
        "unread-count/",
        NotificationUnreadCountView.as_view(),
        name="notification-unread-count",
    ),
    path(
        "mark-all-read/",
        NotificationMarkAllAsReadView.as_view(),
        name="notification-mark-all-read",
    ),
    path(
        "<int:pk>/read/",
        NotificationMarkAsReadView.as_view(),
        name="notification-mark-as-read",
    ),
]