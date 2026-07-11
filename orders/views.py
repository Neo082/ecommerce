
from django.db import transaction
from rest_framework.permissions import IsAuthenticated,IsAdminUser
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.generics import RetrieveAPIView, ListAPIView,GenericAPIView
from .models import Order, Payment
from .serializers import OrderSerializer
import logging
from drf_spectacular.utils import extend_schema
from orders.services.exceptions import PaymentError
from .services.payment_service import PaymentService
from .services.zarinpal import ZarinpalGateway
from .services.email import send_order_email

logger = logging.getLogger('shop')

from .serializers import CreateOrderSerializer,StartPaymentSerializer, VerifyPaymentSerializer
# Create your views here.
@extend_schema(
    tags=["Orders"],
    summary="Create order",
    description="Create order from user's cart",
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

class OrderDetailAPIView(RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return (Order.objects.filter(user=self.request.user).prefetch_related('items__product'))

@extend_schema(
    tags=["Payments"],
    summary="Start payment",
    description="Create payment transaction for order",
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

    	service = PaymentService(ZarinpalGateway())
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

class VerifyPaymentView(GenericAPIView):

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
            	{"detail": "Payment already verified"},
            	status=status.HTTP_200_OK,
        	)

    	service = PaymentService(ZarinpalGateway())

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

@extend_schema(request=None,responses={200: None})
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
@extend_schema(request=None,responses={200: None})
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
@extend_schema(request=None,responses={200: None})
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
