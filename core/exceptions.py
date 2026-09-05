import logging

from rest_framework.views import exception_handler

logger = logging.getLogger("django.request")


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is None:
        request = context.get("request")
        view = context.get("view")

        logger.exception(
            "Unhandled API exception | method=%s path=%s view=%s",
            getattr(request, "method", "unknown"),
            getattr(request, "path", "unknown"),
            view.__class__.__name__ if view else "unknown",
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    return response