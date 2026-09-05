"""
URL configuration for MyFirstProject project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import (TokenObtainPairView,TokenRefreshView,)
from drf_spectacular.views import (SpectacularAPIView,SpectacularSwaggerView,)
from django.views.generic import RedirectView
from rest_framework.throttling import ScopedRateThrottle

class ThrottledTokenObtainPairView(TokenObtainPairView):
    throttle_scope = "login"
    throttle_classes = [ScopedRateThrottle]


class ThrottledTokenRefreshView(TokenRefreshView):
    throttle_scope = "refresh"
    throttle_classes = [ScopedRateThrottle]

urlpatterns = [
    path("api/wishlists/", include("wishlists.urls")),
    path("", RedirectView.as_view(url="/api/docs/", permanent=False)),
    path('admin/', admin.site.urls),
    path('api/products/', include('products.urls')),
    path('api/carts/', include('carts.urls')),
    path('api/orders/', include('orders.urls')),

    path(
        'api/token/',
        ThrottledTokenObtainPairView.as_view(),
        name='token_obtain_pair',
    ),

    path(
        'api/token/refresh/',
        ThrottledTokenRefreshView.as_view(),
        name='token_refresh',
    ),

    path('api/account/', include('account.urls')),
    path(
        'api/schema/',
        SpectacularAPIView.as_view(),
        name='schema',
    ),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
    path("api/", include("reviews.urls")),
    path("api/coupons/", include("coupons.urls")),
    path("api/notifications/", include("notifications.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
