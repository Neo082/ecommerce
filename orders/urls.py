from django.urls import path
from .views import (CreateOrderAPIView,OrderListAPIView,
                    OrderDetailAPIView,StartPaymentView,
                    VerifyPaymentView, FailPaymentView,
                    MyOrdersAPIView,CancelOrderAPIView,
                    DeliverOrderAPIView,ShipOrderAPIView,MockPaymentView,DownloadInvoiceAPIView)


urlpatterns = [
    path('create/', CreateOrderAPIView.as_view(), name='create-order'),

    path('payments/start/',StartPaymentView.as_view()),

    path('payments/verify/',VerifyPaymentView.as_view()),

    path('payments/fail/',FailPaymentView.as_view()),

    path('<int:pk>/',OrderDetailAPIView.as_view(),name='order-detail'),

    path('orders/my/', MyOrdersAPIView.as_view(),name='my-orders'),

    path('<int:pk>/cancel/', CancelOrderAPIView.as_view(),name="cancel-order"),

    path('<int:pk>/ship/',ShipOrderAPIView.as_view()),

    path('<int:pk>/deliver/',DeliverOrderAPIView.as_view()),

    path("payments/mock/<str:authority>/",MockPaymentView.as_view(),name="mock-payment",),

    path("<int:order_id>/invoice/",DownloadInvoiceAPIView.as_view(),name="download-invoice",),
]
