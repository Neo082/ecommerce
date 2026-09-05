
from django.contrib import admin

from .models import User, Address


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id","username","email","phone_number","is_staff","is_active",)

    list_filter = ("is_staff","is_active","is_superuser",)

    search_fields = ("username","email","phone_number",)

    ordering = ("id",)

@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "title",
        "recipient_name",
        "city",
        "is_default",
        "created_at",
    )

    list_filter = (
        "is_default",
        "province",
        "city",
    )

    search_fields = (
        "user__email",
        "recipient_name",
        "phone_number",
        "postal_code",
        "address",
    )

    ordering = ("-created_at",)
