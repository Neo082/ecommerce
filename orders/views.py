
import logging

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect

from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)

from rest_framework import status
from rest_framework.generics import (
    GenericAPIView,
    ListAPIView,
    RetrieveAPIView,
)
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from products.models import Product

from .models import Order, Payment
from .serializers import (
    CreateOrderSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    StartPaymentSerializer,
    VerifyPaymentSerializer,
)
from .services.email import send_order_email
from .services.exceptions import PaymentError
from .services.gateway_factory import GatewayFactory
from .services.invoice import InvoiceService
from .services.payment_service import PaymentService


logger = logging.getLogger("payment")


# ============================================================
# Orders
# ============================================================


@extend_schema(
    tags=["Orders"],
    summary="Create a new order",
    description=(
        "Creates a new order from the authenticated user's current cart. "
        "The cart must contain at least one item and all requested products "
        "must have sufficient inventory."
    ),
    request=CreateOrderSerializer,
    responses={
        201: OpenApiResponse(
            description="Order created successfully.",
        ),
        400: OpenApiResponse(
            description=(
                "Validation error, empty cart, insufficient inventory, "
                "or invalid coupon."
            ),
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class CreateOrderAPIView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = CreateOrderSerializer

    def post(self, request):
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        order = serializer.save()

        return Response(
            {
                "message": "Order created successfully",
                "order_id": order.id,
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=["Orders"],
    summary="List my orders",
    description=(
        "Returns a list of orders belonging to the authenticated user."
    ),
    responses={
        200: OrderListSerializer(many=True),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class OrderListAPIView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderListSerializer

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .order_by("-created_at")
        )


@extend_schema(
    tags=["Orders"],
    summary="Retrieve order details",
    description=(
        "Returns the details of a specific order belonging to "
        "the authenticated user."
    ),
    responses={
        200: OrderDetailSerializer,
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        404: OpenApiResponse(
            description="Order not found.",
        ),
    },
)
class OrderDetailAPIView(RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderDetailSerializer

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .prefetch_related(
                "items__product__images",
            )
        )


@extend_schema(
    tags=["Orders"],
    summary="Filter my orders",
    description=(
        "Returns authenticated user's orders. "
        "Optionally filters by order status."
    ),
    parameters=[
        OpenApiParameter(
            name="status",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            enum=[
                "pending",
                "paid",
                "shipped",
                "delivered",
                "cancelled",
            ],
            description="Filter orders by status.",
        ),
    ],
    responses={
        200: OrderListSerializer(many=True),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)
class MyOrdersAPIView(ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderListSerializer
    queryset = Order.objects.none()

    def get_queryset(self):
        queryset = (
            Order.objects
            .filter(user=self.request.user)
            .order_by("-created_at")
        )

        order_status = self.request.query_params.get("status")

        if order_status:
            queryset = queryset.filter(status=order_status)

        return queryset


@extend_schema(
    tags=["Orders"],
    summary="Cancel an order",
    description=(
        "Cancels an order belonging to the authenticated user and "
        "restores product inventory."
    ),
    request=None,
    responses={
        200: OpenApiResponse(
            description="Order cancelled successfully.",
        ),
        400: OpenApiResponse(
            description="Order cannot be cancelled.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        404: OpenApiResponse(
            description="Order not found.",
        ),
    },
)
class CancelOrderAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        with transaction.atomic():
            try:
                order = (
                    Order.objects
                    .select_for_update()
                    .prefetch_related("items__product")
                    .get(
                        pk=pk,
                        user=request.user,
                    )
                )
            except Order.DoesNotExist:
                return Response(
                    {"detail": "Order not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if order.status == Order.STATUS_CANCELLED:
                return Response(
                    {"detail": "Order already cancelled."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not order.can_transition(Order.STATUS_CANCELLED):
                return Response(
                    {"detail": "Order cannot be cancelled."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            for item in order.items.all():
                product = (
                    Product.objects
                    .select_for_update()
                    .get(pk=item.product_id)
                )

                product.inventory += item.quantity
                product.save(
                    update_fields=["inventory"],
                )

            order.change_status(Order.STATUS_CANCELLED)

        logger.info(
            "Order cancelled | order_id=%s user_id=%s",
            order.id,
            request.user.id,
        )

        send_order_email(
            order,
            subject="Order Cancelled",
            message=(
                f"Your order #{order.id} has been cancelled."
            ),
        )

        return Response(
            {"detail": "Order cancelled successfully."},
            status=status.HTTP_200_OK,
        )


# ============================================================
# Payments
# ============================================================


@extend_schema(
    tags=["Payments"],
    summary="Start payment",
    description=(
        "Creates a payment transaction for an existing pending order "
        "and returns the payment gateway URL."
    ),
    request=StartPaymentSerializer,
    responses={
        200: OpenApiResponse(
            description="Payment started successfully.",
        ),
        400: OpenApiResponse(
            description="Invalid order or payment gateway error.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
    examples=[
        OpenApiExample(
            "Successful payment",
            response_only=True,
            value={
                "payment_id": 10,
                "authority": "A00000000000000000000000000123456789",
                "payment_url": (
                    "https://sandbox.zarinpal.com/pg/StartPay/"
                    "A00000000000000000000000000123456789"
                ),
            },
        ),
    ],
)
class StartPaymentView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = StartPaymentSerializer

    def post(self, request):
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        order = serializer.order

        if order.status != Order.STATUS_PENDING:
            return Response(
                {
                    "detail": (
                        "Payment can only be started for "
                        "a pending order."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment = getattr(order, "payment", None)

        if payment is None:
            return Response(
                {"detail": "Payment record not found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if payment.status == "success":
            return Response(
                {"detail": "Order has already been paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        gateway = GatewayFactory.create()
        service = PaymentService(gateway)

        try:
            result = service.request_payment(payment)

        except PaymentError as exc:
            logger.exception(
                "Payment request failed | order_id=%s payment_id=%s",
                order.id,
                payment.id,
            )

            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "payment_id": payment.id,
                "authority": result["authority"],
                "payment_url": result["payment_url"],
            },
            status=status.HTTP_200_OK,
        )


@extend_schema_view(
    get=extend_schema(
        tags=["Payments"],
        summary="Verify payment",
        description=(
            "Payment gateway callback endpoint. "
            "The gateway redirects the user to this endpoint "
            "using Authority and Status query parameters."
        ),
        parameters=[
            OpenApiParameter(
                name="Authority",
                type=str,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Payment authority.",
            ),
            OpenApiParameter(
                name="Status",
                type=str,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Gateway payment status.",
            ),
        ],
        responses={
            200: OpenApiResponse(
                description="Payment already verified.",
            ),
            400: OpenApiResponse(
                description="Payment verification failed.",
            ),
        },
    ),
    post=extend_schema(
        tags=["Payments"],
        summary="Verify payment manually",
        description=(
            "Verifies a payment manually using its authority."
        ),
        request=VerifyPaymentSerializer,
        responses={
            200: OpenApiResponse(
                description="Payment verified successfully.",
            ),
            400: OpenApiResponse(
                description="Payment verification failed.",
            ),
            401: OpenApiResponse(
                description="Authentication credentials were not provided.",
            ),
        },
    ),
)
class VerifyPaymentView(GenericAPIView):
    serializer_class = VerifyPaymentSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]

        return [IsAuthenticated()]

    def get(self, request):
        authority = request.GET.get("Authority")
        payment_status = request.GET.get("Status")

        if not authority:
            return Response(
                {"detail": "Authority is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if payment_status != "OK":
            with transaction.atomic():
                try:
                    payment = (
                        Payment.objects
                        .select_for_update()
                        .select_related("order")
                        .get(authority=authority)
                    )
                except Payment.DoesNotExist:
                    return Response(
                        {"detail": "Payment not found."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                order = (
                    Order.objects
                    .select_for_update()
                    .get(pk=payment.order_id)
                )

                # A successful payment must never be downgraded.
                if payment.status == "success":
                    logger.info(
                        "Ignoring NOK callback for successful payment | "
                        "payment_id=%s order_id=%s authority=%s",
                        payment.id,
                        order.id,
                        authority,
                    )

                    return redirect(
                        f"{settings.FRONTEND_URL}/payment/success"
                        f"?order={order.id}"
                        f"&ref={payment.ref_id}"
                    )

                # Only pending payments can transition to failed.
                if payment.status == "pending":
                    payment.status = "failed"
                    payment.save(
                        update_fields=["status"],
                    )

                    # Inventory was deducted when the order was created.
                    # Restore it when the payment fails before the order
                    # becomes paid.
                    if order.status == Order.STATUS_PENDING:
                        for item in order.items.all():
                            product = (
                                Product.objects
                                .select_for_update()
                                .get(pk=item.product_id)
                            )

                            product.inventory += item.quantity
                            product.save(
                                update_fields=["inventory"],
                            )

                        order.change_status(
                            Order.STATUS_CANCELLED
                        )

                    logger.info(
                        "Payment cancelled | payment_id=%s "
                        "order_id=%s authority=%s",
                        payment.id,
                        order.id,
                        authority,
                    )

            return redirect(
                f"{settings.FRONTEND_URL}/payment/failed"
                "?reason=cancelled"
            )

        serializer = self.get_serializer(
            data={"authority": authority},
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        payment = serializer.payment

        if payment.status == "success":
            return Response(
                {"detail": "Payment already verified"},
                status=status.HTTP_200_OK,
            )

        gateway = GatewayFactory.create()
        service = PaymentService(gateway)

        try:
            result = service.verify_payment(payment)

        except PaymentError:
            logger.exception(
                "Payment verification failed | payment_id=%s authority=%s",
                payment.id,
                authority,
            )

            return redirect(
                f"{settings.FRONTEND_URL}/payment/failed"
                f"?order={payment.order_id}"
                f"&reason=verification_failed"
            )

        return redirect(
            f"{settings.FRONTEND_URL}/payment/success"
            f"?order={payment.order_id}"
            f"&ref={result['ref_id']}"
        )

    def post(self, request):
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        payment = serializer.payment

        # Ownership check for manual verification.
        if payment.order.user_id != request.user.id:
            return Response(
                {"detail": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if payment.status == "success":
            return Response(
                {
                    "detail": "Payment already verified.",
                    "order_id": payment.order_id,
                    "ref_id": payment.ref_id,
                },
                status=status.HTTP_200_OK,
            )

        gateway = GatewayFactory.create()
        service = PaymentService(gateway)

        try:
            result = service.verify_payment(payment)

        except PaymentError as exc:
            logger.exception(
                "Manual payment verification failed | "
                "payment_id=%s user_id=%s",
                payment.id,
                request.user.id,
            )

            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "detail": "Payment successful.",
                "order_id": payment.order_id,
                "ref_id": result.get("ref_id"),
            },
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=["Payments"],
    summary="Mark payment as failed",
    description=(
        "Marks a pending payment as failed. "
        "Primarily intended for local development and testing."
    ),
    request=VerifyPaymentSerializer,
    responses={
        200: OpenApiResponse(
            description="Payment marked as failed successfully.",
        ),
        400: OpenApiResponse(
            description="Payment cannot be marked as failed.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        404: OpenApiResponse(
            description="Payment not found.",
        ),
    },
)
class FailPaymentView(GenericAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = VerifyPaymentSerializer

    def post(self, request):
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        payment = serializer.payment

        if payment.status == "success":
            return Response(
                {"detail": "Successful payment cannot be failed"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if payment.status == "failed":
            return Response(
                {"detail": "Payment already failed"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        payment.status = "failed"
        payment.save(
            update_fields=["status"],
        )

        logger.warning(
            "Payment %s failed for order %s",
            payment.id,
            payment.order_id,
        )

        return Response(
            {"detail": "Payment failed"},
            status=status.HTTP_200_OK,
        )


# ============================================================
# Admin Orders
# ============================================================


@extend_schema(
    tags=["Admin Orders"],
    summary="Mark order as shipped",
    description=(
        "Marks a paid order as shipped. "
        "Only administrators can perform this action."
    ),
    request=None,
    responses={
        200: OpenApiResponse(
            description="Order shipped successfully.",
        ),
        400: OpenApiResponse(
            description="Invalid order state.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        403: OpenApiResponse(
            description="Only administrators can perform this action.",
        ),
        404: OpenApiResponse(
            description="Order not found.",
        ),
    },
)
class ShipOrderAPIView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)

        if not order.can_transition(Order.STATUS_SHIPPED):
            return Response(
                {"detail": "Order cannot be marked as shipped."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.change_status(Order.STATUS_SHIPPED)

        logger.info(
            "Order shipped | order_id=%s admin_id=%s",
            order.id,
            request.user.id,
        )

        send_order_email(
            order,
            subject="Order Shipped",
            message=(
                f"Your order #{order.id} has been shipped."
            ),
        )

        return Response(
            {"detail": "Order shipped successfully."},
            status=status.HTTP_200_OK,
        )


@extend_schema(
    tags=["Admin Orders"],
    summary="Mark order as delivered",
    description=(
        "Marks a shipped order as delivered. "
        "Only administrators can perform this action."
    ),
    request=None,
    responses={
        200: OpenApiResponse(
            description="Order delivered successfully.",
        ),
        400: OpenApiResponse(
            description="Invalid order state.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        403: OpenApiResponse(
            description="Only administrators can perform this action.",
        ),
        404: OpenApiResponse(
            description="Order not found.",
        ),
    },
)
class DeliverOrderAPIView(APIView):
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)

        if not order.can_transition(Order.STATUS_DELIVERED):
            return Response(
                {"detail": "Order cannot be marked as delivered."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.change_status(Order.STATUS_DELIVERED)

        logger.info(
            "Order delivered | order_id=%s admin_id=%s",
            order.id,
            request.user.id,
        )

        send_order_email(
            order,
            subject="Order Delivered",
            message=(
                f"Your order #{order.id} has been delivered."
            ),
        )

        return Response(
            {"detail": "Order delivered successfully."},
            status=status.HTTP_200_OK,
        )


# ============================================================
# Mock Payment
# ============================================================


@extend_schema(
    tags=["Payments"],
    summary="Mock payment gateway",
    description=(
        "Fake payment gateway for local development and testing."
    ),
    request=None,
    responses={
        200: OpenApiResponse(
            description="Mock payment gateway HTML page.",
        ),
        302: OpenApiResponse(
            description="Redirects to payment verification.",
        ),
    },
)
class MockPaymentView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, authority):
        payment_status = request.GET.get("status")

        if payment_status == "success":
            return redirect(
                "/api/orders/payments/verify/"
                f"?Authority={authority}&Status=OK"
            )

        if payment_status == "failed":
            return redirect(
                "/api/orders/payments/verify/"
                f"?Authority={authority}&Status=NOK"
            )

        html = f"""
        <html>
        <head>
            <title>Mock Payment Gateway</title>
        </head>

        <body style="font-family: Arial; margin:40px">

            <h1>🧪 Mock Payment Gateway</h1>

            <hr>

            <p>
                <strong>Authority:</strong>
                {authority}
            </p>

            <br>

            <a href="?status=success">
                <button
                    style="
                        padding:10px;
                        background:green;
                        color:white;
                        font-size:18px;
                    "
                >
                    پرداخت موفق
                </button>
            </a>

            <br><br>

            <a href="?status=failed">
                <button
                    style="
                        padding:10px;
                        background:red;
                        color:white;
                        font-size:18px;
                    "
                >
                    پرداخت ناموفق
                </button>
            </a>

        </body>
        </html>
        """

        return HttpResponse(html)


# ============================================================
# Invoice
# ============================================================


@extend_schema(
    tags=["Orders"],
    summary="Download order invoice",
    description=(
        "Downloads the PDF invoice for an order belonging to "
        "the authenticated user."
    ),
    responses={
        200: OpenApiResponse(
            description="PDF invoice file.",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        404: OpenApiResponse(
            description="Order not found.",
        ),
    },
)
class DownloadInvoiceAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):
        order = get_object_or_404(
            Order,
            pk=order_id,
            user=request.user,
        )

        pdf = InvoiceService.generate(order)

        response = HttpResponse(
            pdf,
            content_type="application/pdf",
        )

        response["Content-Disposition"] = (
            f'attachment; filename="invoice-{order.id}.pdf"'
        )

        return response