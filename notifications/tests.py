from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from django.test import override_settings
from .models import Notification


User = get_user_model()


@override_settings(SECURE_SSL_REDIRECT=False)
class NotificationListTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notification_user",
            email="user@example.com",
            password="TestPassword123!",
            phone_number="09120000001",
        )

        self.other_user = User.objects.create_user(
            username="other_notification_user",
            email="other@example.com",
            password="TestPassword123!",
            phone_number="09120000002",
        )

        self.url = "/api/notifications/"

    def test_unauthenticated_user_cannot_list_notifications(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_authenticated_user_gets_only_own_notifications(self):
        own_notification = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="My Notification",
            message="My message",
        )

        Notification.objects.create(
            user=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Other Notification",
            message="Other message",
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["results"][0]["id"],
            own_notification.id,
        )

        self.assertEqual(
            len(response.data["results"]),
            1,
        )

    def test_notifications_are_ordered_by_newest_first(self):
        first = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="First",
            message="First message",
        )

        second = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Second",
            message="Second message",
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["results"][0]["id"],
            second.id,
        )

        self.assertEqual(
            response.data["results"][1]["id"],
            first.id,
        )

@override_settings(SECURE_SSL_REDIRECT=False)
class NotificationMarkAsReadTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notification_user",
            email="user@example.com",
            password="TestPassword123!",
            phone_number="09120000001",
        )

        self.other_user = User.objects.create_user(
            username="other_notification_user",
            email="other@example.com",
            password="TestPassword123!",
            phone_number="09120000002",
        )

        self.notification = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Test Notification",
            message="Test message",
            is_read=False,
        )

        self.other_notification = Notification.objects.create(
            user=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Other Notification",
            message="Other message",
            is_read=False,
        )

        self.url = f"/api/notifications/{self.notification.id}/read/"

    def test_unauthenticated_user_cannot_mark_notification_as_read(self):
        response = self.client.patch(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_can_mark_own_notification_as_read(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.patch(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.notification.refresh_from_db()

        self.assertTrue(self.notification.is_read)

        self.assertTrue(response.data["is_read"])

    def test_user_cannot_mark_other_users_notification_as_read(self):
        self.client.force_authenticate(user=self.user)

        url = f"/api/notifications/{self.other_notification.id}/read/"

        response = self.client.patch(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.other_notification.refresh_from_db()

        self.assertFalse(self.other_notification.is_read)

    def test_marking_already_read_notification_is_idempotent(self):
        self.notification.is_read = True
        self.notification.save(update_fields=["is_read"])

        self.client.force_authenticate(user=self.user)

        response = self.client.patch(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.notification.refresh_from_db()

        self.assertTrue(self.notification.is_read)
        self.assertTrue(response.data["is_read"])

@override_settings(SECURE_SSL_REDIRECT=False)
class NotificationMarkAllAsReadTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notification_user",
            email="user@example.com",
            password="TestPassword123!",
            phone_number="09120000001",
        )

        self.other_user = User.objects.create_user(
            username="other_notification_user",
            email="other@example.com",
            password="TestPassword123!",
            phone_number="09120000002",
        )

        self.url = "/api/notifications/mark-all-read/"

    def test_unauthenticated_user_cannot_mark_all_notifications_as_read(self):
        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_can_mark_all_own_unread_notifications_as_read(self):
        first = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="First",
            message="First message",
            is_read=False,
        )

        second = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.ORDER_PAID,
            title="Second",
            message="Second message",
            is_read=False,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["updated_count"],
            2,
        )

        first.refresh_from_db()
        second.refresh_from_db()

        self.assertTrue(first.is_read)
        self.assertTrue(second.is_read)

    def test_already_read_notifications_are_not_counted(self):
        unread = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Unread",
            message="Unread message",
            is_read=False,
        )

        read = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Read",
            message="Read message",
            is_read=True,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["updated_count"],
            1,
        )

        unread.refresh_from_db()
        read.refresh_from_db()

        self.assertTrue(unread.is_read)
        self.assertTrue(read.is_read)

    def test_only_current_users_notifications_are_updated(self):
        own_notification = Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Own",
            message="Own message",
            is_read=False,
        )

        other_notification = Notification.objects.create(
            user=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Other",
            message="Other message",
            is_read=False,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["updated_count"],
            1,
        )

        own_notification.refresh_from_db()
        other_notification.refresh_from_db()

        self.assertTrue(own_notification.is_read)
        self.assertFalse(other_notification.is_read)

    def test_mark_all_read_with_no_unread_notifications(self):
        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Already Read",
            message="Already read message",
            is_read=True,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["updated_count"],
            0,
        )

@override_settings(SECURE_SSL_REDIRECT=False)
class NotificationUnreadCountTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="notification_user",
            email="user@example.com",
            password="TestPassword123!",
            phone_number="09120000001",
        )

        self.other_user = User.objects.create_user(
            username="other_notification_user",
            email="other@example.com",
            password="TestPassword123!",
            phone_number="09120000002",
        )

        self.url = "/api/notifications/unread-count/"

    def test_unauthenticated_user_cannot_get_unread_count(self):
        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_user_gets_own_unread_count(self):
        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Unread 1",
            message="Message 1",
            is_read=False,
        )

        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Unread 2",
            message="Message 2",
            is_read=False,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            2,
        )

    def test_read_notifications_are_not_counted(self):
        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Unread",
            message="Unread message",
            is_read=False,
        )

        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Read",
            message="Read message",
            is_read=True,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

    def test_other_users_notifications_are_not_counted(self):
        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Own",
            message="Own message",
            is_read=False,
        )

        Notification.objects.create(
            user=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Other 1",
            message="Other message 1",
            is_read=False,
        )

        Notification.objects.create(
            user=self.other_user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Other 2",
            message="Other message 2",
            is_read=False,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

    def test_unread_count_is_zero_when_user_has_no_unread_notifications(self):
        Notification.objects.create(
            user=self.user,
            notification_type=Notification.NotificationType.SYSTEM,
            title="Read",
            message="Read message",
            is_read=True,
        )

        self.client.force_authenticate(user=self.user)

        response = self.client.get(self.url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["count"],
            0,
        )
