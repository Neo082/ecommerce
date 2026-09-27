from django.db import models
from django.conf import settings
from products.models import Product
from coupons.models import Coupon
# Create your models here.

class Order(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_PAID = 'paid'
    STATUS_SHIPPED = 'shipped'
    STATUS_DELIVERED = 'delivered'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = (
        (STATUS_PENDING, 'Pending'),
        (STATUS_PAID, 'Paid'),
        (STATUS_SHIPPED, 'Shipped'),
        (STATUS_DELIVERED, 'Delivered'),
        (STATUS_CANCELLED, 'Cancelled'),
    )

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='orders')
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )

    discount_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    cart_snapshot_hash = models.CharField(max_length=64, null=True, blank=True)

    shipping_recipient_name = models.CharField(
        max_length=150,
        null=True,
        blank=True,
    )
    shipping_phone_number = models.CharField(
        max_length=11,
        null=True,
        blank=True,
    )
    shipping_province = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )
    shipping_city = models.CharField(
        max_length=100,
        null=True,
        blank=True,
    )
    shipping_postal_code = models.CharField(
        max_length=10,
        null=True,
        blank=True,
    )
    shipping_address = models.TextField(
        null=True,
        blank=True,
    )

    def __str__(self):
        return f'Order #{self.id}'

    def can_transition(self, new_status):
        allowed = {
            'pending': ['paid', 'cancelled'],
            'paid': ['shipped'],
            'shipped': ['delivered'],
            'delivered': [],
            'cancelled': [],
        }
        return new_status in allowed[self.status]

    def change_status(self, new_status):
        if not self.can_transition(new_status):
            raise ValueError(f"Cannot change from {self.status} to {new_status}")
        self.status = new_status
        self.save(update_fields=['status'])

class OrderItem(models.Model):

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT
    )

    quantity = models.PositiveIntegerField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )


    def __str__(self):
        return f'{self.product.name}'

class Payment(models.Model):

    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
    )

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='payment'
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    authority = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    ref_id = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    card_pan = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    fee = models.PositiveIntegerField(
        default=0
    )

    fee_type = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["authority"],
                condition=models.Q(authority__isnull=False),
                name="unique_payment_authority",
            ),
        ]

    def __str__(self):
        return f"Payment {self.id}"
