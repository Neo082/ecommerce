from rest_framework.test import APITestCase
from rest_framework import status
from django.test import override_settings
from django.urls import reverse

from account.models import User
from products.models import Category, Product

from reviews.models import Review


@override_settings(SECURE_SSL_REDIRECT=False)
class ReviewAPITest(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="user",
            email="user@test.com",
            phone_number="09123333333",
            password="password123",
        )

        self.other_user = User.objects.create_user(
            username="other",
            email="other@test.com",
            phone_number="09124444444",
            password="password123",
        )

        self.category = Category.objects.create(
            name="Phone",
            slug="phone",
        )

        self.product = Product.objects.create(
            name="Samsung",
            slug="samsung",
            price=500,
            inventory=10,
            category=self.category,
        )


    def authenticate(self):
        self.client.force_authenticate(
            user=self.user
        )


    def test_create_review_success(self):

        self.authenticate()

        url = reverse(
            "product-reviews",
            kwargs={
                "slug": self.product.slug
            }
        )

        response = self.client.post(
            url,
            {
                "rating": 5,
                "title": "Excellent",
                "comment": "Very good product",
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED
        )

        self.assertEqual(
            Review.objects.count(),
            1
        )


    def test_create_duplicate_review(self):

        self.authenticate()

        Review.objects.create(
            product=self.product,
            user=self.user,
            rating=5,
            comment="First review",
        )

        url = reverse(
            "product-reviews",
            kwargs={
                "slug": self.product.slug
            }
        )

        response = self.client.post(
            url,
            {
                "rating": 4,
                "comment": "Second review",
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST
        )


    def test_get_product_reviews(self):

        Review.objects.create(
            product=self.product,
            user=self.user,
            rating=5,
            comment="Approved",
            is_approved=True,
        )

        Review.objects.create(
            product=self.product,
            user=self.other_user,
            rating=2,
            comment="Hidden",
            is_approved=False,
        )

        url = reverse(
            "product-reviews",
            kwargs={
                "slug": self.product.slug
            }
        )

        response = self.client.get(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )

        self.assertEqual(
            len(response.data["results"]),
            1
        )


    def test_update_review_owner(self):

        self.authenticate()

        review = Review.objects.create(
            product=self.product,
            user=self.user,
            rating=3,
            comment="Old",
        )

        url = reverse(
            "review-detail",
            kwargs={
                "pk": review.id
            }
        )

        response = self.client.patch(
            url,
            {
                "rating":5,
            }
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK
        )


    def test_delete_review_owner(self):

        self.authenticate()

        review = Review.objects.create(
            product=self.product,
            user=self.user,
            rating=5,
            comment="Delete me",
        )

        url = reverse(
            "review-detail",
            kwargs={
                "pk": review.id
            }
        )

        response = self.client.delete(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT
        )
