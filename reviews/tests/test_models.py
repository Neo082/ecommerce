from django.test import TestCase

from account.models import User
from products.models import Category, Product

from reviews.models import Review


class ReviewModelTest(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            phone_number="09120000000",
            password="password123",
        )

        self.category = Category.objects.create(
            name="Mobile",
            slug="mobile",
        )

        self.product = Product.objects.create(
            name="iPhone",
            slug="iphone",
            price=1000,
            inventory=10,
            category=self.category,
        )

    def test_create_review(self):
        review = Review.objects.create(
            product=self.product,
            user=self.user,
            rating=5,
            title="Great",
            comment="Excellent product",
        )

        self.assertEqual(review.rating, 5)
        self.assertEqual(review.user, self.user)
        self.assertEqual(review.product, self.product)

    def test_unique_review_per_product_user(self):
        Review.objects.create(
            product=self.product,
            user=self.user,
            rating=5,
            comment="First",
        )

        with self.assertRaises(Exception):
            Review.objects.create(
                product=self.product,
                user=self.user,
                rating=4,
                comment="Second",
            )