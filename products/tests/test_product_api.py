from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from account.models import User
from products.models import Category, Product
from reviews.models import Review


class ProductRatingSummaryAPITests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="ratinguser",
            email="rating@example.com",
            phone_number="09120000001",
            password="testpass123",
        )

        self.user2 = User.objects.create_user(
            username="ratinguser2",
            email="rating2@example.com",
            phone_number="09120000002",
            password="testpass123",
        )

        self.category = Category.objects.create(
            name="Test Category",
            slug="test-category",
        )

        self.product = Product.objects.create(
            name="Test Product",
            slug="test-product",
            description="Test product description",
            price=Decimal("100000.00"),
            inventory=10,
            category=self.category,
            is_active=True,
        )

        self.url = reverse(
            "product-detail",
            kwargs={"slug": self.product.slug},
        )

    def create_review(self, user, rating, is_approved=True):
        return Review.objects.create(
            user=user,
            product=self.product,
            rating=rating,
            comment=f"Review {rating}",
            is_approved=is_approved,
        )

    def test_product_detail_returns_average_rating(self):
        self.create_review(self.user, 5)
        self.create_review(self.user2, 4)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["average_rating"], 4.5)

    def test_product_detail_returns_review_count(self):
        self.create_review(self.user, 5)
        self.create_review(self.user2, 4)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["review_count"], 2)

    def test_rating_distribution_returns_all_ratings(self):
        self.create_review(self.user, 5)
        self.create_review(self.user2, 3)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            response.data["rating_distribution"],
            {
                "5": 1,
                "4": 0,
                "3": 1,
                "2": 0,
                "1": 0,
            },
        )

    def test_rating_distribution_counts_multiple_reviews(self):
        users = [
            User.objects.create_user(
                username=f"user{i}",
                email=f"user{i}@example.com",
                phone_number=f"0912000000{i + 3}",
                password="testpass123",
            )
            for i in range(5)
        ]

        ratings = [5, 5, 5, 4, 2]

        for user, rating in zip(users, ratings):
            self.create_review(user, rating)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(
            response.data["rating_distribution"],
            {
                "5": 3,
                "4": 1,
                "3": 0,
                "2": 1,
                "1": 0,
            },
        )

    def test_unapproved_reviews_are_excluded_from_rating_summary(self):
        self.create_review(
            self.user,
            5,
            is_approved=True,
        )

        self.create_review(
            self.user2,
            1,
            is_approved=False,
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(response.data["review_count"], 1)
        self.assertEqual(response.data["average_rating"], 5.0)

        self.assertEqual(
            response.data["rating_distribution"],
            {
                "5": 1,
                "4": 0,
                "3": 0,
                "2": 0,
                "1": 0,
            },
        )

    def test_product_without_reviews_returns_zero_summary(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(response.data["average_rating"], 0.0)
        self.assertEqual(response.data["review_count"], 0)

        self.assertEqual(
            response.data["rating_distribution"],
            {
                "5": 0,
                "4": 0,
                "3": 0,
                "2": 0,
                "1": 0,
            },
        )

    def test_rating_distribution_total_equals_review_count(self):
        ratings = [5, 5, 4, 4, 4, 3, 2, 1]

        users = [
            User.objects.create_user(
                username=f"distributionuser{i}",
                email=f"distribution{i}@example.com",
                phone_number=f"091300000{i + 1}",
                password="testpass123",
            )
            for i in range(len(ratings))
        ]

        for user, rating in zip(users, ratings):
            self.create_review(user, rating)

        response = self.client.get(self.url)

        distribution = response.data["rating_distribution"]

        total_distribution = sum(distribution.values())

        self.assertEqual(
            total_distribution,
            response.data["review_count"],
        )

    def test_average_rating_is_rounded_to_one_decimal(self):
        users = [
            User.objects.create_user(
                username=f"rounduser{i}",
                email=f"round{i}@example.com",
                phone_number=f"091400000{i + 1}",
                password="testpass123",
            )
            for i in range(3)
        ]

        ratings = [5, 4, 4]

        for user, rating in zip(users, ratings):
            self.create_review(user, rating)

        response = self.client.get(self.url)

        self.assertEqual(
            response.data["average_rating"],
            4.3,
        )