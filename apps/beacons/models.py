import uuid

from django.db import models


class Beacon(models.Model):
	uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
	code = models.CharField(max_length=64, unique=True)
	name = models.CharField(max_length=120)
	mac_address = models.CharField(max_length=17, unique=True, null=True, blank=True)
	building = models.ForeignKey('navigation.Building', on_delete=models.SET_NULL, null=True, blank=True, related_name='beacons')
	node = models.ForeignKey('navigation.NavigationNode', on_delete=models.SET_NULL, null=True, blank=True, related_name='beacons')
	description = models.TextField(blank=True)
	is_active = models.BooleanField(default=True)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ['name']

	def __str__(self):
		return f"{self.code} ({self.name})"


class BeaconMessage(models.Model):
	beacon = models.ForeignKey(Beacon, on_delete=models.CASCADE, related_name='beacon_messages')
	message = models.ForeignKey('messaging.Message', on_delete=models.CASCADE, related_name='beacon_messages')
	version = models.ForeignKey('messaging.MessageVersion', on_delete=models.CASCADE, related_name='beacon_messages')
	is_active = models.BooleanField(default=True)
	starts_at = models.DateTimeField(null=True, blank=True)
	ends_at = models.DateTimeField(null=True, blank=True)
	priority = models.PositiveSmallIntegerField(default=0)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ['-priority', '-created_at']
		unique_together = ('beacon', 'message', 'version')

	def __str__(self):
		return f"{self.beacon.code} -> {self.message.title} v{self.version.version_number}"
