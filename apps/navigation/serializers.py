from rest_framework import serializers

from apps.beacons.models import Beacon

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


class BuildingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Building
        fields = '__all__'


class FloorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Floor
        fields = '__all__'


class NavigationNodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationNode
        fields = '__all__'


class NavigationEdgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = NavigationEdge
        fields = '__all__'


class PointOfInterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = PointOfInterest
        fields = '__all__'


class QRCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = QRCode
        fields = '__all__'


class EvacuationAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = EvacuationAlert
        fields = '__all__'
        read_only_fields = ('triggered_by', 'resolved_at')


class NavigationBeaconSerializer(serializers.ModelSerializer):
    class Meta:
        model = Beacon
        fields = ('id', 'code', 'name', 'mac_address', 'building', 'node', 'is_active')


class StaffBuildingStateSerializer(serializers.Serializer):
    building_code = serializers.CharField()
    building_name = serializers.CharField()
    floors_count = serializers.IntegerField()
    nodes_count = serializers.IntegerField()
    edges_count = serializers.IntegerField()
    beacons_count = serializers.IntegerField()
    active_alerts_count = serializers.IntegerField()
    last_alerts = EvacuationAlertSerializer(many=True)


class StaffBuildingPreviewSerializer(serializers.Serializer):
    building = serializers.DictField()
    warnings = serializers.ListField(child=serializers.CharField())


class NavigationConfigSnapshotSerializer(serializers.ModelSerializer):
    building_code = serializers.CharField(source='building.code', read_only=True)

    class Meta:
        model = NavigationConfigSnapshot
        fields = ('id', 'building', 'building_code', 'version', 'note', 'payload', 'release_notes', 'created_by', 'created_at')
        read_only_fields = ('version', 'payload', 'created_by', 'created_at')


class PublicQRCodeSerializer(serializers.ModelSerializer):
    code_uuid = serializers.CharField(source='code_value')

    class Meta:
        model = QRCode
        fields = ('id', 'code_uuid')


class PublicPOISerializer(serializers.ModelSerializer):
    qr_codes = PublicQRCodeSerializer(many=True, read_only=True)

    class Meta:
        model = PointOfInterest
        fields = ('id', 'name', 'qr_codes')


class PublicNodeBeaconSerializer(serializers.ModelSerializer):
    class Meta:
        model = Beacon
        fields = ('id', 'code', 'mac_address')


class PublicNavigationNodeSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source='name')
    beacons = serializers.SerializerMethodField()
    pois = serializers.SerializerMethodField()

    class Meta:
        model = NavigationNode
        fields = ('id', 'x', 'y', 'label', 'beacons', 'pois')

    def get_beacons(self, obj):
        qs = obj.beacons.filter(is_active=True).exclude(mac_address='').exclude(mac_address__isnull=True)
        return PublicNodeBeaconSerializer(qs, many=True).data

    def get_pois(self, obj):
        qs = obj.points_of_interest.filter(is_public=True).prefetch_related('qr_codes')
        return PublicPOISerializer(qs, many=True).data


class PublicNavigationEdgeSerializer(serializers.ModelSerializer):
    from_node = serializers.IntegerField(source='from_node_id')
    to_node = serializers.IntegerField(source='to_node_id')
    distance = serializers.FloatField(source='distance_m')

    class Meta:
        model = NavigationEdge
        fields = ('id', 'from_node', 'to_node', 'distance', 'voice_instruction', 'visual_instruction')


class PublicFloorMapSerializer(serializers.ModelSerializer):
    nodes = serializers.SerializerMethodField()
    edges = serializers.SerializerMethodField()

    class Meta:
        model = Floor
        fields = ('id', 'level', 'nodes', 'edges')

    def get_nodes(self, obj):
        queryset = obj.nodes.filter(is_active=True).order_by('code')
        return PublicNavigationNodeSerializer(queryset, many=True).data

    def get_edges(self, obj):
        queryset = obj.edges.filter(is_active=True)
        return PublicNavigationEdgeSerializer(queryset, many=True).data


class PublicBuildingNavigationSerializer(serializers.ModelSerializer):
    floors = serializers.SerializerMethodField()
    active_evacuation = serializers.SerializerMethodField()

    class Meta:
        model = Building
        fields = ('id', 'code', 'name', 'active_evacuation', 'floors')

    def get_floors(self, obj):
        floors = obj.floors.order_by('level')
        return PublicFloorMapSerializer(floors, many=True).data

    def get_active_evacuation(self, obj):
        alert = obj.evacuation_alerts.filter(status=EvacuationAlert.STATUS_ACTIVE).first()
        if alert:
            return {'id': alert.id, 'status': alert.status}
        return None
