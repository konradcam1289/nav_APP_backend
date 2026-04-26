from django.contrib import admin

from .models import Beacon, BeaconMessage


@admin.register(Beacon)
class BeaconAdmin(admin.ModelAdmin):
	list_display = ('code', 'name', 'mac_address', 'building', 'node', 'is_active')
	search_fields = ('code', 'name', 'mac_address')
	list_filter = ('is_active', 'building')


@admin.register(BeaconMessage)
class BeaconMessageAdmin(admin.ModelAdmin):
	list_display = ('beacon', 'message', 'version', 'priority', 'is_active')
	list_filter = ('is_active',)
