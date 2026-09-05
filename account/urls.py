from django.urls import path
from .views import (RegisterAPIView, ProfileAPIView, ProfileUpdateAPIView,
                    ChangePasswordAPIView, LogoutAPIView,AddressListCreateAPIView,
AddressDetailAPIView)

urlpatterns = [
    path('register/', RegisterAPIView.as_view(), name='register'),
    path('profile/', ProfileAPIView.as_view(), name='profile'),
    path('profile/update/', ProfileUpdateAPIView.as_view(), name='profile-update'),
    path('change-password/', ChangePasswordAPIView.as_view(), name='change-password'),
    path('logout/', LogoutAPIView.as_view()),
    path('addresses/', AddressListCreateAPIView.as_view(), name='address-list-create'),
    path('addresses/<int:pk>/', AddressDetailAPIView.as_view(), name='address-detail'),
]

