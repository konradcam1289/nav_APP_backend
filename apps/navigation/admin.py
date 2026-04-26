from django.contrib import admin

from .models import (
    Building,
    EvacuationAlert,
    Floor,
    NavigationConfigSnapshot,
    NavigationEdge,
    NavigationNode,
    PointOfInterest,
    QRCode,
)


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_active')
    search_fields = ('code', 'name')
    list_filter = ('is_active',)


@admin.register(Floor)
class FloorAdmin(admin.ModelAdmin):
    list_display = ('building', 'level', 'name')
    search_fields = ('name', 'building__code')
    list_filter = ('building',)


@admin.register(NavigationNode)
class NavigationNodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'floor', 'x', 'y', 'is_active')
    search_fields = ('code', 'name', 'floor__building__code')
    list_filter = ('floor', 'is_active')


@admin.register(NavigationEdge)
class NavigationEdgeAdmin(admin.ModelAdmin):
    list_display = ('floor', 'from_node', 'to_node', 'distance_m', 'is_active')
    search_fields = ('from_node__code', 'to_node__code', 'floor__building__code')
    list_filter = ('floor', 'is_active')


@admin.register(PointOfInterest)
class PointOfInterestAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'floor', 'node', 'is_public')
    search_fields = ('code', 'name', 'floor__building__code')
    list_filter = ('floor', 'is_public')


@admin.register(QRCode)
class QRCodeAdmin(admin.ModelAdmin):
    list_display = ('poi', 'code_value', 'is_active')
    search_fields = ('poi__code', 'poi__name', 'code_value')
    list_filter = ('is_active',)


@admin.register(EvacuationAlert)
class EvacuationAlertAdmin(admin.ModelAdmin):
    list_display = ('building', 'title', 'status', 'created_at', 'resolved_at')
    search_fields = ('building__code', 'title')
    list_filter = ('status', 'building')


@admin.register(NavigationConfigSnapshot)
class NavigationConfigSnapshotAdmin(admin.ModelAdmin):
    list_display = ('building', 'version', 'created_by', 'created_at')
    search_fields = ('building__code', 'note')
    list_filter = ('building',)
