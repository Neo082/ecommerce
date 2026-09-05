from django.contrib import admin

from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "product",
        "user",
        "rating",
        "is_approved",
        "created_at",
    )

    list_filter = (
        "rating",
        "is_approved",
        "created_at",
    )

    search_fields = (
        "product__name",
        "user__username",
        "user__email",
        "title",
        "comment",
    )

    autocomplete_fields = (
        "product",
        "user",
    )

    list_editable = (
        "is_approved",
    )

    ordering = (
        "-created_at",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            None,
            {
                "fields": (
                    "product",
                    "user",
                    "rating",
                    "title",
                    "comment",
                )
            },
        ),
        (
            "Moderation",
            {
                "fields": (
                    "is_approved",
                )
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )
