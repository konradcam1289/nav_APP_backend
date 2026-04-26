from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    PublicBuildingNavigationViewSet,
    StaffBeaconViewSet,
    StaffBuildingViewSet,
    StaffEvacuationAlertViewSet,
    StaffFloorViewSet,
    StaffNavigationEdgeViewSet,
    StaffNavigationNodeViewSet,
    StaffPointOfInterestViewSet,
    StaffQRCodeViewSet,
)

public_router = DefaultRouter()
public_router.register('buildings', PublicBuildingNavigationViewSet, basename='public-navigation-building')

staff_router = DefaultRouter()
staff_router.register('buildings', StaffBuildingViewSet, basename='staff-navigation-building')
staff_router.register('beacons', StaffBeaconViewSet, basename='staff-navigation-beacon')
staff_router.register('floors', StaffFloorViewSet, basename='staff-navigation-floor')
staff_router.register('nodes', StaffNavigationNodeViewSet, basename='staff-navigation-node')
staff_router.register('edges', StaffNavigationEdgeViewSet, basename='staff-navigation-edge')
staff_router.register('points-of-interest', StaffPointOfInterestViewSet, basename='staff-navigation-poi')
staff_router.register('qr-codes', StaffQRCodeViewSet, basename='staff-navigation-qr')
staff_router.register('evacuation-alerts', StaffEvacuationAlertViewSet, basename='staff-navigation-evacuation')

urlpatterns = [
    path('public/navigation/', include(public_router.urls)),
    path('staff/navigation/', include(staff_router.urls)),
]
