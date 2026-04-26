from django.db import models


class Building(models.Model):
    code = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.code} ({self.name})'


class Floor(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='floors')
    level = models.IntegerField()
    name = models.CharField(max_length=120)
    map_reference = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['building_id', 'level']
        unique_together = ('building', 'level')

    def __str__(self):
        return f'{self.building.code} L{self.level} ({self.name})'


class NavigationNode(models.Model):
    floor = models.ForeignKey(Floor, on_delete=models.CASCADE, related_name='nodes')
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=120)
    x = models.FloatField(default=0.0)
    y = models.FloatField(default=0.0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']
        unique_together = ('floor', 'code')

    def __str__(self):
        return f'{self.floor.building.code}:{self.code}'


class NavigationEdge(models.Model):
    floor = models.ForeignKey(Floor, on_delete=models.CASCADE, related_name='edges')
    from_node = models.ForeignKey(NavigationNode, on_delete=models.CASCADE, related_name='outgoing_edges')
    to_node = models.ForeignKey(NavigationNode, on_delete=models.CASCADE, related_name='incoming_edges')
    distance_m = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    voice_instruction = models.CharField(max_length=255)
    visual_instruction = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['from_node_id', 'to_node_id']
        unique_together = ('floor', 'from_node', 'to_node')

    def __str__(self):
        return f'{self.from_node.code} -> {self.to_node.code}'


class PointOfInterest(models.Model):
    floor = models.ForeignKey(Floor, on_delete=models.CASCADE, related_name='points_of_interest')
    node = models.ForeignKey(NavigationNode, on_delete=models.PROTECT, related_name='points_of_interest')
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=120)
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['code']
        unique_together = ('floor', 'code')

    def __str__(self):
        return f'{self.code} ({self.name})'


class QRCode(models.Model):
    poi = models.ForeignKey(PointOfInterest, on_delete=models.CASCADE, related_name='qr_codes')
    code_value = models.CharField(max_length=255, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['poi_id', 'code_value']

    def __str__(self):
        return f'{self.poi.code}: {self.code_value}'


class EvacuationAlert(models.Model):
    STATUS_ACTIVE = 'active'
    STATUS_RESOLVED = 'resolved'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Active'),
        (STATUS_RESOLVED, 'Resolved'),
    ]

    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='evacuation_alerts')
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    triggered_by = models.ForeignKey(
        'auth.User',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='evacuation_alerts_triggered',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.building.code}: {self.title} ({self.status})'


class NavigationConfigSnapshot(models.Model):
    building = models.ForeignKey(Building, on_delete=models.CASCADE, related_name='config_snapshots')
    version = models.PositiveIntegerField()
    payload = models.JSONField(default=dict)
    release_notes = models.JSONField(default=dict, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        'auth.User',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='navigation_config_snapshots_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-version']
        unique_together = ('building', 'version')

    def __str__(self):
        return f'{self.building.code} v{self.version}'
