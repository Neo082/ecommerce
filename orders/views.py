
from django.db import transaction
from rest_framework.permissions import IsAuthenticated,IsAdminUser,AllowAny
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import RetrieveAPIView, ListAPIView,GenericAPIView
from .models import Order, Payment
from .serializers import OrderSerializer
import logging
from drf_spectacular.utils import (extend_schema,OpenApiExample,OpenApiParameter,OpenApiResponse,OpenApiParameter,)
from drf_spectacular.utils import extend_schema_view
from orders.services.exceptions import PaymentError
from .services.payment_service import PaymentService
from .services.zarinpal import ZarinpalGateway
from .services.email import send_order_email
from orders.services.gateway_factory import GatewayFactory
from django.http import HttpResponse
from django.shortcuts import redirect
logger = logging.getLogger('payment')

from .serializers import CreateOrderSerializer,StartPaymentSerializer, VerifyPaymentSerializer
# Create your views here.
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
            response={
                "type": "object",
                "properties": {
                    "message": {
                        "type": "string",
                        "example": "Order created successfully",
                    },
                    "order_id": {
                        "type": "integer",
                        "example": 15,
                    },
                },
            },
        ),
        400: OpenApiResponse(
            description="Validation error (empty cart or insufficient inventory).",
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
    examples=[
        OpenApiExample(
            "Successful Response",
            response_only=True,
            value={
                "message": "Order created successfully",
                "order_id": 15,
            },
        ),
    ],
)
class CreateOrderAPIView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = CreateOrderSerializer

    def post(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)

        order = serializer.save()

        return Response(
            {
                'message': 'Order created successfully',
                'order_id': order.id,
            },
            status=status.HTTP_201_CREATED
        )

@extend_schema(
    tags=["Orders"],
    summary="Retrieve order details",
    description=(
        "Returns the details of a specific order that belongs to the "
        "authenticated user, including all order items."
    ),
    responses={
        200: OrderSerializer,
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
        404: OpenApiResponse(
            description="Order not found.",
        ),
    },
)

class OrderDetailAPIView(RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (Order.objects.filter(user=self.request.user).prefetch_related('items__product'))

@extend_schema(
    tags=["Payments"],
    summary="Start payment",
    description=(
        "Creates a payment transaction for an existing pending order and "
        "returns the payment gateway URL."
    ),
    request=StartPaymentSerializer,
    responses={
        200: OpenApiResponse(
            description="Payment started successfully.",
            response={
                "type": "object",
                "properties": {
                    "payment_id": {
                        "type": "integer",
                        "example": 10,
                    },
                    "authority": {
                        "type": "string",
                        "example": "A00000000000000000000000000123456789",
                    },
                    "payment_url": {
                        "type": "string",
                        "example": "https://sandbox.zarinpal.com/pg/StartPay/A00000000000000000000000000123456789",
                    },
                },
            },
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
                "payment_url": "https://sandbox.zarinpal.com/pg/StartPay/A00000000000000000000000000123456789",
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

    	payment = order.payment

    	gateway = GatewayFactory.create()
    	service = PaymentService(gateway)
    	try :
            result = service.request_payment(payment)
    	except PaymentError as exc:
                logger.exception("Payment request failed")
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
        summary="Verify payment (Gateway callback)",
        description=(
            "Payment gateway callback endpoint. "
            "The gateway redirects the user to this endpoint after payment "
            "using the `Authority` and `Status` query parameters."
        ),
        parameters=[
            OpenApiParameter(
                name="Authority",
                type=str,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Payment authority received from the payment gateway.",
            ),
            OpenApiParameter(
                name="Status",
                type=str,
                location=OpenApiParameter.QUERY,
                required=True,
                description="Gateway payment status. Usually `OK` or `NOK`.",
            ),
        ],
        responses={
            200: OpenApiResponse(
                description="Payment verified successfully.",
            ),
            400: OpenApiResponse(
                description="Verification failed or payment was cancelled.",
            ),
        },
    ),
    post=extend_schema(
        tags=["Payments"],
        summary="Verify payment manually",
        description=(
            "Verifies a payment manually using the payment authority."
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

    permission_classes = [AllowAny]
    serializer_class = VerifyPaymentSerializer

    def get(self, request):
        authority = request.GET.get("Authority")
        payment_status = request.GET.get("Status")

        if not authority:
            return Response(
                {"detail": "Authority is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if payment_status != "OK":
            logger.info(
                "User cancelled payment | authority=%s",
                authority,
            )
            return Response(
                {"detail": "Payment was cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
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
            logger.info(
                "Starting payment verification | payment_id=%s authority=%s",
                payment.id,
                authority,
            )
            result = service.verify_payment(payment)
        except PaymentError as exc:
            logger.exception("Payment verification failed")
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not result["success"]:
            payment.status = "failed"
            payment.save(update_fields=["status"])
            logger.warning(
                "Payment verification failed | payment_id=%s order_id=%s authority=%s",
                payment.id,
                payment.order.id,
                payment.authority,
            )
            return Response(
                {"detail": "Payment verification failed"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            payment.status = "success"
            payment.ref_id = result["ref_id"]
            payment.save(update_fields=["status", "ref_id"])

            order = payment.order
            order.change_status("paid")
            logger.info(
                "Payment verified successfully | payment_id=%s order_id=%s ref_id=%s",
                payment.id,
                order.id,
                payment.ref_id,
            )

            #send_order_email(
            #    order,
            #    subject="Payment Successful",
            #    message=f"Your order #{order.id} has been paid successfully.",
            #)

        return Response(
            {
                "detail": "Payment successful",
                "order_id": order.id,
                "ref_id": payment.ref_id,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):

    	serializer = self.get_serializer(
        	data=request.data,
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
                result = service.verify_payment(
                    payment=payment,
                    authority=payment.authority,
                )
    	except PaymentError as exc:
                logger.exception("Payment verification failed")
                return Response(
                    {"detail": str(exc)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

    	if not result["success"]:
        	payment.status = "failed"
        	payment.save(update_fields=["status"])

        	return Response(
            		{"detail": "Payment verification failed"},
            		status=status.HTTP_400_BAD_REQUEST,
        	)

    	with transaction.atomic():
        	payment.status = "success"
        	payment.ref_id = result["ref_id"]
        	payment.save(update_fields=["status", "ref_id"])

        	order = payment.order
        	order.change_status("paid")

        	logger.info(
            		f"Payment {payment.id} verified for order {order.id}"
        	)

        	send_order_email(
            		order,
            		subject="Payment Successful",
            		message=f"Your order #{order.id} has been paid successfully.",
        	)

    	return Response(
        	{
            		"detail": "Payment successful",
            		"order_id": order.id,
            		"ref_id": payment.ref_id,
        	},
        	status=status.HTTP_200_OK,
    	)

@extend_schema(
    tags=["Payments"],
    summary="Mark payment as failed",
    description=(
        "Marks a pending payment as failed. "
        "This endpoint is primarily intended for testing and manual payment management."
    ),
    request=VerifyPaymentSerializer,
    responses={
        200: OpenApiResponse(
            description="Payment marked as failed successfully.",
        ),
        400: OpenApiResponse(
            description=(
                "Invalid payment authority, payment is already failed, "
                "or payment has already been verified."
            ),
        ),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
    examples=[
        OpenApiExample(
            "Request",
            request_only=True,
            value={
                "authority": "MOCK123"
            },
        ),
        OpenApiExample(
            "Successful Response",
            response_only=True,
            value={
                "detail": "Payment failed"
            },
        ),
    ],
)

class FailPaymentView(GenericAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = VerifyPaymentSerializer

    def post(self, request):

        serializer = self.get_serializer(
            data=request.data,
            context={'request': request}
        )

        serializer.is_valid(raise_exception=True)

        payment = serializer.payment

        if payment.status == 'success':
            return Response(
                {'detail': 'Successful payment cannot be failed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        if payment.status == 'failed':
            return Response(
                {'detail': 'Payment already failed'},
                status=status.HTTP_400_BAD_REQUEST
            )
        payment.status = 'failed'
        payment.save(update_fields=['status'])
        logger.warning(f"Payment {payment.id} failed for order {payment.order.id}")
        return Response({'detail': 'Payment failed'})

@extend_schema(
    tags=["Orders"],
    summary="List my orders",
    description=(
        "Returns a list of orders belonging to the authenticated user. "
        "Results can be filtered by order status using the optional "
        "`status` query parameter."
    ),
    parameters=[
        OpenApiParameter(
            name="status",
            type=str,
            location=OpenApiParameter.QUERY,
            required=False,
            description=(
                "Filter orders by status. "
                "Allowed values: pending, paid, shipped, delivered, cancelled."
            ),
            enum=[
                "pending",
                "paid",
                "shipped",
                "delivered",
                "cancelled",
            ],
        ),
    ],
    responses={
        200: OrderSerializer(many=True),
        401: OpenApiResponse(
            description="Authentication credentials were not provided.",
        ),
    },
)

class MyOrdersAPIView(ListAPIView):

    permission_classes = [IsAuthenticated]
    queryset = Order.objects.none()
    serializer_class = OrderSerializer
    def get_queryset(self):

        if getattr(self, 'swagger_fake_view', False):
            return Order.objects.none()

        queryset = Order.objects.filter(
            user=self.request.user
        ).prefetch_related(
            'items__product'
        ).order_by('-id')

        status = self.request.query_params.get('status')

        if status:
            queryset = queryset.filter(status=status)

        return queryset

@extend_schema(
    tags=["Orders"],
    summary="Cancel an order",
    description=(
        "Cancels an existing order owned by the authenticated user. "
        "Product inventory is restored automatically."
    ),
    request=None,
    responses={
        200: OpenApiResponse(
            description="Order cancelled successfully.",
        ),
        400: OpenApiResponse(
            description="Order cannot be cancelled or is already cancelled.",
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

        try:
            order = Order.objects.get(
                id=pk,
                user=request.user
            )
        except Order.DoesNotExist:
            return Response(
                {"detail": "Order not found"},
                status=status.HTTP_404_NOT_FOUND
            )

        if order.status == 'cancelled':
            return Response(
                {"detail": "Order already cancelled"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not order.can_transition('cancelled'):
            return Response({"detail": "Order cannot be cancelled"},status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():

            # 🔁 برگرداندن موجودی کالا
            for item in order.items.select_related('product'):
                product = item.product
                product.inventory += item.quantity
                product.save(update_fields=['inventory'])

            order.change_status('cancelled')
            logger.info(f"Order {order.id} cancelled by user {request.user.id}")
            send_order_email(order,subject="Order Cancelled",message=f"Your order #{order.id} has been cancelled.")

        return Response({"detail": "Order cancelled successfully"})

@extend_schema(
    tags=["Admin Orders"],
    summary="Mark order as shipped",
    description=(
        "Marks a paid order as shipped. "
        "This endpoint is available only to administrators."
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

        try:
            order = Order.objects.get(pk=pk)

        except Order.DoesNotExist:
            return Response(
                {'detail': 'Order not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            if not order.can_transition('shipped'):
                return Response(
                    {'error': 'Invalid transition'},
                    status=400
                )

            order.change_status('shipped')
            send_order_email(
                order,
                subject="Order Shipped",
                message=f"Your order #{order.id} has been shipped."
            )

        except ValueError as e:
            return Response(
                {'detail': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({
            'detail': 'Order shipped successfully'
        })

@extend_schema(
    tags=["Admin Orders"],
    summary="Mark order as delivered",
    description=(
        "Marks a shipped order as delivered. "
        "This endpoint is available only to administrators."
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

        try:
            order = Order.objects.get(pk=pk)

        except Order.DoesNotExist:
            return Response(
                {'detail': 'Order not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            if not order.can_transition('delivered'):
                return Response(
                    {'error': 'Invalid transition'},
                    status=400
                )

            order.change_status('delivered')
            send_order_email(
                order,
                subject="Order Delivered",
                message=f"Your order #{order.id} has been delivered."
            )

        except ValueError as e:
            return Response(
                {'detail': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response({
            'detail': 'Order delivered successfully'
        })
@extend_schema(
    tags=["Payments"],
    summary="Mock payment gateway",
    description=(
        "Mock payment gateway used for local development and testing. "
        "Displays a simple HTML page that lets you simulate a successful "
        "or failed payment."
    ),
    request=None,
    responses={
        200: OpenApiResponse(
            description="Mock payment gateway HTML page.",
        ),
        302: OpenApiResponse(
            description="Redirects to the payment verification endpoint.",
        ),
    },
)
class MockPaymentView(APIView):
    permission_classes = []

    def get(self, request, authority):

        payment_status = request.GET.get("status")

        if payment_status == "success":
            return redirect(
                f"/api/orders/payments/verify/"
                f"?Authority={authority}&Status=OK"
            )

        if payment_status == "failed":
            return redirect(
                f"/api/orders/payments/verify/"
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

            <p><strong>Authority:</strong> {authority}</p>

            <br>

            <a href="?status=success">
                <button style="padding:10px;background:green;color:white;font-size:18px;">
                    پرداخت موفق
                </button>
            </a>

            <br><br>

            <a href="?status=failed">
                <button style="padding:10px;background:red;color:white;font-size:18px;">
                    پرداخت ناموفق
                </button>
            </a>

        </body>

        </html>
        """

        return HttpResponse(html)
