from django.test import TestCase, override_settings
from django.core.cache import cache
from .models import Address
from rest_framework import status
from rest_framework.test import APITestCase
from django.contrib.auth import get_user_model
from django.urls import reverse


User = get_user_model()

@override_settings(SECURE_SSL_REDIRECT=False)
class RefreshTokenRateLimitTests(APITestCase):

    def setUp(self):
        cache.clear()

        self.user = User.objects.create_user(
            username="refresh_ratelimit",
            email="refresh_ratelimit@example.com",
            password="TestPassword123!",
        )

        response = self.client.post(
            "/api/token/",
            {
                "email": "refresh_ratelimit@example.com",
                "password": "TestPassword123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.refresh_token = response.data["refresh"]

    def test_refresh_is_rate_limited_after_ten_requests(self):
        for _ in range(10):
            response = self.client.post(
                "/api/token/refresh/",
                {
                    "refresh": self.refresh_token,
                },
                format="json",
            )

            self.assertEqual(
                response.status_code,
                status.HTTP_200_OK,
            )

            self.refresh_token = response.data["refresh"]

        response = self.client.post(
            "/api/token/refresh/",
            {
                "refresh": self.refresh_token,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

@override_settings(SECURE_SSL_REDIRECT=False)
class LoginRateLimitTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="ratelimit",
            email="ratelimit@example.com",
            password="TestPassword123!",
        )

    def test_login_is_rate_limited_after_five_requests(self):
        url = "/api/token/"

        for _ in range(5):
            response = self.client.post(
                url,
                {
                    "email": self.user.email,
                    "password": "WrongPassword123!",
                },
                format="json",
            )

            self.assertNotEqual(response.status_code, 429)

        response = self.client.post(
            url,
            {
                "email": self.user.email,
                "password": "WrongPassword123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 429)

class AddressModelTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            phone_number='09123456789',
            password='TestPassword123'
        )

        self.address = Address.objects.create(
            user=self.user,
            title='Home',
            recipient_name='Test User',
            phone_number='09123456789',
            province='Tehran',
            city='Tehran',
            postal_code='1234567890',
            address='Test street, Test alley',
        )

    def test_address_is_created(self):
        self.assertEqual(Address.objects.count(), 1)
        self.assertEqual(self.address.user, self.user)

    def test_address_belongs_to_user(self):
        self.assertIn(self.address, self.user.addresses.all())

    def test_is_default_is_false_by_default(self):
        self.assertFalse(self.address.is_default)

    def test_address_str(self):
        self.assertEqual(
            str(self.address),
            'Home - test@example.com'
        )

@override_settings(SECURE_SSL_REDIRECT=False)
class AddressAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            phone_number='09123456789',
            password='TestPassword123'
        )

        self.other_user = User.objects.create_user(
            username='otheruser',
            email='other@example.com',
            phone_number='09987654321',
            password='TestPassword123'
        )

        self.address = Address.objects.create(
            user=self.user,
            title='Home',
            recipient_name='Test User',
            phone_number='09123456789',
            province='Tehran',
            city='Tehran',
            postal_code='1234567890',
            address='Test street, Test alley',
        )

        self.client.force_authenticate(user=self.user)

    def test_authenticated_user_can_list_own_addresses(self):
        response = self.client.get('/api/account/addresses/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(
            response.data['results'][0]['id'],
            self.address.id
        )

    def test_unauthenticated_user_cannot_list_addresses(self):
        self.client.force_authenticate(user=None)

        response = self.client.get('/api/account/addresses/')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_user_can_create_address(self):
        data = {
            'title': 'Work',
            'recipient_name': 'Test User',
            'phone_number': '09123456789',
            'province': 'Tehran',
            'city': 'Tehran',
            'postal_code': '1234567890',
            'address': 'Work address',
            'is_default': False,
        }

        response = self.client.post(
            '/api/account/addresses/',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        address = Address.objects.get(id=response.data['id'])

        self.assertEqual(address.user, self.user)

    def test_user_cannot_access_other_users_address(self):
        other_address = Address.objects.create(
            user=self.other_user,
            title='Other Home',
            recipient_name='Other User',
            phone_number='09987654321',
            province='Shiraz',
            city='Shiraz',
            postal_code='9876543210',
            address='Other address',
        )

        response = self.client.get(
            f'/api/account/addresses/{other_address.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_default_address_replaces_previous_default(self):
        self.address.is_default = True
        self.address.save()

        data = {
            'title': 'New Home',
            'recipient_name': 'Test User',
            'phone_number': '09123456789',
            'province': 'Tehran',
            'city': 'Tehran',
            'postal_code': '1234567890',
            'address': 'New home address',
            'is_default': True,
        }

        response = self.client.post(
            '/api/account/addresses/',
            data,
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.address.refresh_from_db()

        self.assertFalse(self.address.is_default)

    def test_user_can_update_own_address(self):
        response = self.client.patch(
            f'/api/account/addresses/{self.address.id}/',
            {
                'title': 'Updated Home',
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.address.refresh_from_db()

        self.assertEqual(self.address.title, 'Updated Home')

    def test_updating_address_to_default_replaces_previous_default(self):
        self.address.is_default = True
        self.address.save()

        second_address = Address.objects.create(
            user=self.user,
            title='Work',
            recipient_name='Test User',
            phone_number='09123456789',
            province='Tehran',
            city='Tehran',
            postal_code='1234567890',
            address='Work address',
            is_default=False,
        )

        response = self.client.patch(
            f'/api/account/addresses/{second_address.id}/',
            {
                'is_default': True,
            },
            format='json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.address.refresh_from_db()
        second_address.refresh_from_db()

        self.assertFalse(self.address.is_default)
        self.assertTrue(second_address.is_default)

    def test_user_can_delete_own_address(self):
        response = self.client.delete(
            f'/api/account/addresses/{self.address.id}/'
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.assertFalse(
            Address.objects.filter(id=self.address.id).exists()
        )
