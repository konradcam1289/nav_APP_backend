from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    AdminAuditLogViewSet,
    AdminBeaconMessageViewSet,
    AdminBeaconViewSet,
    AdminMessageVersionViewSet,
    AdminMessageViewSet,
    HealthView,
    MobileBeaconMessagesView,
)

admin_router = DefaultRouter()
admin_router.register('beacons', AdminBeaconViewSet, basename='admin-beacon')
admin_router.register('messages', AdminMessageViewSet, basename='admin-message')
admin_router.register('message-versions', AdminMessageVersionViewSet, basename='admin-message-version')
admin_router.register('beacon-messages', AdminBeaconMessageViewSet, basename='admin-beacon-message')
admin_router.register('audit-logs', AdminAuditLogViewSet, basename='admin-audit-log')

urlpatterns = [
    path('health/', HealthView.as_view(), name='health'),
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('', include('apps.navigation.urls')),
    path('admin/', include(admin_router.urls)),
    path('mobile/beacons/<str:beacon_code>/messages/', MobileBeaconMessagesView.as_view(), name='mobile-beacon-messages'),
]
