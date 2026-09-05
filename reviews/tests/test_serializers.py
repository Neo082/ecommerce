from django.test import TestCase
from rest_framework.test import APIRequestFactory

from account.models import User
from products.models import Category, Product

from reviews.models import Review
from reviews.serializers import CreateReviewSerializer


class ReviewSerializerTest(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="user1",
            email="user1@test.com",
            phone_number="09121111111",
            password="password123",
        )

        self.category = Category.objects.create(
            name="Laptop",
            slug="laptop",
        )

        self.product = Product.objects.create(
            name="Macbook",
            slug="macbook",
            price=2000,
            inventory=5,
            category=self.category,
        )

        self.request = APIRequestFactory().post("/")
        self.request.user = self.user


    def test_create_review_serializer(self):

        serializer = CreateReviewSerializer(
            data={
                "rating":5,
                "title":"Nice",
                "comment":"Good product",
            },
            context={
                "request":self.request,
                "product":self.product,
            }
        )

        self.assertTrue(serializer.is_valid())
