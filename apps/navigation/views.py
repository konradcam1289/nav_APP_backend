from django.utils import timezone
from django.db import transaction
from django.db.models import F, Max, Q
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.roles import get_user_role_names
from apps.accounts.permissions import HasBackendRole, IsAdminRole, IsEditorOrAdminRole, IsPublisherOrAdminRole
from apps.audit.models import AuditLog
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
from .serializers import (
    BuildingSerializer,
    EvacuationAlertSerializer,
    FloorSerializer,
    NavigationConfigSnapshotSerializer,
    NavigationBeaconSerializer,
    NavigationEdgeSerializer,
    NavigationNodeSerializer,
    PointOfInterestSerializer,
    PublicBuildingNavigationSerializer,
    QRCodeSerializer,
    StaffBuildingPreviewSerializer,
    StaffBuildingStateSerializer,
)


def create_navigation_audit_log(*, actor, action, instance, metadata=None):
    role_names = sorted(get_user_role_names(actor))
    AuditLog.objects.create(
        actor=actor if actor and actor.is_authenticated else None,
        actor_role=role_names[0] if role_names else '',
        action=action,
        entity_type=instance.__class__.__name__,
        entity_id=str(instance.pk),
        metadata=metadata or {},
    )


def _extract_payload_sets(payload):
    building = (payload or {}).get('building') or {}
    floors = building.get('floors', [])

    nodes = set()
    edges = set()
    pois = set()
    beacons = {}

    for floor in floors:
        level = floor.get('level')
        for node in floor.get('nodes', []):
            nodes.add((level, node.get('code')))
        for edge in floor.get('edges', []):
            edges.add((level, edge.get('from_node'), edge.get('to_node')))
        for poi in floor.get('points_of_interest', []):
            pois.add((level, poi.get('code')))
        for beacon in floor.get('beacons', []):
            beacons[beacon.get('code')] = beacon.get('mac_address')

    return nodes, edges, pois, beacons


def _build_release_notes(current_payload, previous_payload):
    cur_nodes, cur_edges, cur_pois, cur_beacons = _extract_payload_sets(current_payload)
    prev_nodes, prev_edges, prev_pois, prev_beacons = _extract_payload_sets(previous_payload)

    added_nodes = sorted(list(cur_nodes - prev_nodes))
    removed_nodes = sorted(list(prev_nodes - cur_nodes))
    added_edges = sorted(list(cur_edges - prev_edges))
    removed_edges = sorted(list(prev_edges - cur_edges))
    added_pois = sorted(list(cur_pois - prev_pois))
    removed_pois = sorted(list(prev_pois - cur_pois))

    cur_beacon_set = set(cur_beacons.keys())
    prev_beacon_set = set(prev_beacons.keys())
    added_beacons = sorted(list(cur_beacon_set - prev_beacon_set))
    removed_beacons = sorted(list(prev_beacon_set - cur_beacon_set))
    changed_beacons = sorted([
        code for code in (cur_beacon_set & prev_beacon_set)
        if cur_beacons.get(code) != prev_beacons.get(code)
    ])

    return {
        'summary': {
            'added_nodes': len(added_nodes),
            'removed_nodes': len(removed_nodes),
            'added_edges': len(added_edges),
            'removed_edges': len(removed_edges),
            'added_pois': len(added_pois),
            'removed_pois': len(removed_pois),
            'added_beacons': len(added_beacons),
            'removed_beacons': len(removed_beacons),
            'changed_beacon_mac': len(changed_beacons),
        },
        'changes': {
            'added_nodes': added_nodes,
            'removed_nodes': removed_nodes,
            'added_edges': added_edges,
            'removed_edges': removed_edges,
            'added_pois': added_pois,
            'removed_pois': removed_pois,
            'added_beacons': added_beacons,
            'removed_beacons': removed_beacons,
            'changed_beacon_mac': changed_beacons,
        },
    }


class PublicBuildingNavigationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = Building.objects.filter(is_active=True).prefetch_related(
        'floors',
        'floors__nodes',
        'floors__nodes__beacons',
        'floors__nodes__points_of_interest',
        'floors__nodes__points_of_interest__qr_codes',
        'floors__edges',
        'evacuation_alerts',
    )
    serializer_class = PublicBuildingNavigationSerializer
    permission_classes = [AllowAny]
    lookup_field = 'code'


class StaffRoleModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, HasBackendRole]
    audit_scope = 'navigation'

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated(), HasBackendRole()]
        if self.action in ('create', 'update', 'partial_update'):
            return [IsAuthenticated(), IsEditorOrAdminRole()]
        if self.action == 'destroy':
            return [IsAuthenticated(), IsAdminRole()]
        return [permission() for permission in self.permission_classes]

    def perform_create(self, serializer):
        instance = serializer.save()
        create_navigation_audit_log(actor=self.request.user, action=f'{self.audit_scope}.create', instance=instance)

    def perform_update(self, serializer):
        instance = serializer.save()
        create_navigation_audit_log(actor=self.request.user, action=f'{self.audit_scope}.update', instance=instance)

    def perform_destroy(self, instance):
        create_navigation_audit_log(actor=self.request.user, action=f'{self.audit_scope}.delete', instance=instance)
        instance.delete()


class StaffBuildingViewSet(StaffRoleModelViewSet):
    queryset = Building.objects.all()
    serializer_class = BuildingSerializer
    lookup_field = 'code'
    audit_scope = 'navigation_building'

    @action(detail=True, methods=['get'])
    def state(self, request, code=None):
        building = self.get_object()
        floors_qs = building.floors.all()
        floor_ids = list(floors_qs.values_list('id', flat=True))
        data = {
            'building_code': building.code,
            'building_name': building.name,
            'floors_count': floors_qs.count(),
            'nodes_count': NavigationNode.objects.filter(floor_id__in=floor_ids).count(),
            'edges_count': NavigationEdge.objects.filter(floor_id__in=floor_ids).count(),
            'beacons_count': Beacon.objects.filter(building=building).count(),
            'active_alerts_count': EvacuationAlert.objects.filter(building=building, status=EvacuationAlert.STATUS_ACTIVE).count(),
            'last_alerts': EvacuationAlertSerializer(
                EvacuationAlert.objects.filter(building=building).order_by('-created_at')[:5],
                many=True,
            ).data,
        }
        serializer = StaffBuildingStateSerializer(data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'])
    def preview(self, request, code=None):
        building = self.get_object()
        _, warnings = self._validate_building_config(building)
        preview_data = {
            'building': PublicBuildingNavigationSerializer(building).data,
            'warnings': warnings,
        }
        serializer = StaffBuildingPreviewSerializer(preview_data)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'], url_path='validate-config')
    def validate_config(self, request, code=None):
        building = self.get_object()
        blockers, warnings = self._validate_building_config(building)
        return Response({'blockers': blockers, 'warnings': warnings}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['get'])
    def snapshots(self, request, code=None):
        building = self.get_object()
        snapshots = building.config_snapshots.select_related('created_by').all()
        serializer = NavigationConfigSnapshotSerializer(snapshots, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='publish-snapshot')
    def publish_snapshot(self, request, code=None):
        building = self.get_object()
        note = request.data.get('note', '')

        if not request.user.is_authenticated or not IsPublisherOrAdminRole().has_permission(request, self):
            return Response({'detail': 'You do not have permission to publish snapshots.'}, status=status.HTTP_403_FORBIDDEN)

        blockers, _warnings = self._validate_building_config(building)
        if blockers:
            return Response(
                {
                    'detail': 'Configuration is not publishable.',
                    'blockers': blockers,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        payload = {'building': PublicBuildingNavigationSerializer(building).data}
        previous_snapshot = building.config_snapshots.order_by('-version').first()
        previous_payload = previous_snapshot.payload if previous_snapshot else {}
        release_notes = _build_release_notes(payload, previous_payload)
        current_max = building.config_snapshots.aggregate(max_version=Max('version'))['max_version'] or 0
        snapshot = NavigationConfigSnapshot.objects.create(
            building=building,
            version=current_max + 1,
            payload=payload,
            release_notes=release_notes,
            note=note,
            created_by=request.user,
        )
        create_navigation_audit_log(
            actor=request.user,
            action='navigation_building.publish_snapshot',
            instance=building,
            metadata={'snapshot_version': snapshot.version, 'snapshot_id': snapshot.id},
        )
        serializer = NavigationConfigSnapshotSerializer(snapshot)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='rollback-snapshot')
    def rollback_snapshot(self, request, code=None):
        building = self.get_object()
        if not request.user.is_authenticated or not IsAdminRole().has_permission(request, self):
            return Response({'detail': 'You do not have permission to rollback snapshots.'}, status=status.HTTP_403_FORBIDDEN)

        version = request.data.get('version')
        if not version:
            return Response({'detail': 'Field "version" is required.'}, status=status.HTTP_400_BAD_REQUEST)

        snapshot = building.config_snapshots.filter(version=version).first()
        if not snapshot:
            return Response({'detail': 'Snapshot version not found.'}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            self._restore_from_snapshot(building, snapshot.payload)

        create_navigation_audit_log(
            actor=request.user,
            action='navigation_building.rollback_snapshot',
            instance=building,
            metadata={'snapshot_version': snapshot.version, 'snapshot_id': snapshot.id},
        )
        return Response({'status': 'ok', 'rolled_back_to_version': snapshot.version}, status=status.HTTP_200_OK)

    def _validate_building_config(self, building):
        blockers = []
        warnings = []

        floor_count = Floor.objects.filter(building=building).count()
        if floor_count == 0:
            blockers.append('Building has no floors.')

        active_node_count = NavigationNode.objects.filter(floor__building=building, is_active=True).count()
        if active_node_count == 0:
            blockers.append('No active navigation nodes found.')

        active_beacons = Beacon.objects.filter(building=building, is_active=True)
        if not active_beacons.exists():
            blockers.append('No active beacons found for this building.')

        missing_mac_count = active_beacons.filter(Q(mac_address__isnull=True) | Q(mac_address='')).count()
        if missing_mac_count:
            blockers.append(f'{missing_mac_count} active beacon(s) have no MAC address configured.')

        inconsistent_edges_count = NavigationEdge.objects.filter(floor__building=building, is_active=True).exclude(
            from_node__floor_id=F('floor_id'), to_node__floor_id=F('floor_id')
        ).count()
        if inconsistent_edges_count:
            blockers.append(f'{inconsistent_edges_count} active edge(s) reference nodes from another floor.')

        inactive_nodes = NavigationNode.objects.filter(floor__building=building, is_active=False).count()
        if inactive_nodes:
            warnings.append(f'{inactive_nodes} navigation nodes are inactive.')

        return blockers, warnings

    def _restore_from_snapshot(self, building, payload):
        building_data = (payload or {}).get('building') or {}
        if building_data.get('name'):
            building.name = building_data['name']
            building.save(update_fields=['name', 'updated_at'])

        floors_data = building_data.get('floors', [])
        active_node_ids = set()
        active_edge_ids = set()
        active_poi_ids = set()
        active_beacon_ids = set()

        for floor_data in floors_data:
            floor, _ = Floor.objects.get_or_create(
                building=building,
                level=floor_data.get('level', 0),
                defaults={
                    'name': floor_data.get('name', f"Floor {floor_data.get('level', 0)}"),
                    'map_reference': floor_data.get('map_reference', ''),
                },
            )
            floor.name = floor_data.get('name', floor.name)
            floor.map_reference = floor_data.get('map_reference', floor.map_reference)
            floor.save(update_fields=['name', 'map_reference', 'updated_at'])

            node_by_code = {}
            for node_data in floor_data.get('nodes', []):
                node, _ = NavigationNode.objects.get_or_create(
                    floor=floor,
                    code=node_data.get('code'),
                    defaults={
                        'name': node_data.get('name', node_data.get('code', 'Node')),
                        'x': node_data.get('x', 0.0),
                        'y': node_data.get('y', 0.0),
                        'is_active': True,
                    },
                )
                node.name = node_data.get('name', node.name)
                node.x = node_data.get('x', node.x)
                node.y = node_data.get('y', node.y)
                node.is_active = True
                node.save(update_fields=['name', 'x', 'y', 'is_active', 'updated_at'])
                node_by_code[node.code] = node
                active_node_ids.add(node.id)

            node_by_id = {node.id: node for node in node_by_code.values()}
            for edge_data in floor_data.get('edges', []):
                from_ref = edge_data.get('from_node')
                to_ref = edge_data.get('to_node')
                from_node = node_by_id.get(from_ref) if isinstance(from_ref, int) else node_by_code.get(from_ref)
                to_node = node_by_id.get(to_ref) if isinstance(to_ref, int) else node_by_code.get(to_ref)
                if not from_node or not to_node:
                    continue
                distance = edge_data.get('distance') or edge_data.get('distance_m', 0)
                edge, _ = NavigationEdge.objects.get_or_create(
                    floor=floor,
                    from_node=from_node,
                    to_node=to_node,
                    defaults={
                        'distance_m': distance,
                        'voice_instruction': edge_data.get('voice_instruction', ''),
                        'visual_instruction': edge_data.get('visual_instruction', ''),
                        'is_active': True,
                    },
                )
                edge.distance_m = distance
                edge.voice_instruction = edge_data.get('voice_instruction', edge.voice_instruction)
                edge.visual_instruction = edge_data.get('visual_instruction', edge.visual_instruction)
                edge.is_active = True
                edge.save(update_fields=['distance_m', 'voice_instruction', 'visual_instruction', 'is_active', 'updated_at'])
                active_edge_ids.add(edge.id)

            for poi_data in floor_data.get('points_of_interest', []):
                node = node_by_code.get(poi_data.get('node_code'))
                if not node:
                    continue
                poi, _ = PointOfInterest.objects.get_or_create(
                    floor=floor,
                    code=poi_data.get('code'),
                    defaults={
                        'name': poi_data.get('name', poi_data.get('code', 'POI')),
                        'node': node,
                        'is_public': True,
                    },
                )
                poi.name = poi_data.get('name', poi.name)
                poi.node = node
                poi.is_public = True
                poi.save(update_fields=['name', 'node', 'is_public', 'updated_at'])
                active_poi_ids.add(poi.id)

            for beacon_data in floor_data.get('beacons', []):
                node = node_by_code.get(beacon_data.get('node_code'))
                if not node:
                    continue
                beacon, _ = Beacon.objects.get_or_create(
                    code=beacon_data.get('code'),
                    defaults={
                        'name': beacon_data.get('name', beacon_data.get('code', 'Beacon')),
                        'mac_address': beacon_data.get('mac_address'),
                        'building': building,
                        'node': node,
                        'is_active': True,
                    },
                )
                beacon.name = beacon_data.get('name', beacon.name)
                beacon.mac_address = beacon_data.get('mac_address', beacon.mac_address)
                beacon.building = building
                beacon.node = node
                beacon.is_active = True
                beacon.save(update_fields=['name', 'mac_address', 'building', 'node', 'is_active', 'updated_at'])
                active_beacon_ids.add(beacon.id)

        NavigationNode.objects.filter(floor__building=building).exclude(id__in=active_node_ids).update(is_active=False)
        NavigationEdge.objects.filter(floor__building=building).exclude(id__in=active_edge_ids).update(is_active=False)
        PointOfInterest.objects.filter(floor__building=building).exclude(id__in=active_poi_ids).update(is_public=False)
        Beacon.objects.filter(building=building).exclude(id__in=active_beacon_ids).update(is_active=False)


class StaffFloorViewSet(StaffRoleModelViewSet):
    queryset = Floor.objects.select_related('building')
    serializer_class = FloorSerializer
    audit_scope = 'navigation_floor'


class StaffNavigationNodeViewSet(StaffRoleModelViewSet):
    queryset = NavigationNode.objects.select_related('floor', 'floor__building')
    serializer_class = NavigationNodeSerializer
    audit_scope = 'navigation_node'


class StaffNavigationEdgeViewSet(StaffRoleModelViewSet):
    queryset = NavigationEdge.objects.select_related('floor', 'from_node', 'to_node')
    serializer_class = NavigationEdgeSerializer
    audit_scope = 'navigation_edge'


class StaffPointOfInterestViewSet(StaffRoleModelViewSet):
    queryset = PointOfInterest.objects.select_related('floor', 'node')
    serializer_class = PointOfInterestSerializer
    audit_scope = 'navigation_poi'


class StaffQRCodeViewSet(StaffRoleModelViewSet):
    queryset = QRCode.objects.select_related('poi')
    serializer_class = QRCodeSerializer
    audit_scope = 'navigation_qr_code'


class StaffBeaconViewSet(StaffRoleModelViewSet):
    queryset = Beacon.objects.select_related('building', 'node')
    serializer_class = NavigationBeaconSerializer
    audit_scope = 'navigation_beacon'


class StaffEvacuationAlertViewSet(viewsets.ModelViewSet):
    queryset = EvacuationAlert.objects.select_related('building', 'triggered_by')
    serializer_class = EvacuationAlertSerializer
    permission_classes = [IsAuthenticated, HasBackendRole]

    def get_permissions(self):
        if self.action in ('list', 'retrieve'):
            return [IsAuthenticated(), HasBackendRole()]
        if self.action in ('create', 'resolve'):
            return [IsAuthenticated(), IsPublisherOrAdminRole()]
        if self.action in ('update', 'partial_update', 'destroy'):
            return [IsAuthenticated(), IsAdminRole()]
        return [permission() for permission in self.permission_classes]

    def perform_create(self, serializer):
        instance = serializer.save(triggered_by=self.request.user)
        create_navigation_audit_log(actor=self.request.user, action='navigation_evacuation_alert.create', instance=instance)

    def perform_update(self, serializer):
        instance = serializer.save()
        create_navigation_audit_log(actor=self.request.user, action='navigation_evacuation_alert.update', instance=instance)

    def perform_destroy(self, instance):
        create_navigation_audit_log(actor=self.request.user, action='navigation_evacuation_alert.delete', instance=instance)
        instance.delete()

    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        alert = self.get_object()
        alert.status = EvacuationAlert.STATUS_RESOLVED
        alert.resolved_at = timezone.now()
        alert.save(update_fields=['status', 'resolved_at'])
        create_navigation_audit_log(actor=request.user, action='navigation_evacuation_alert.resolve', instance=alert)
        return Response(self.get_serializer(alert).data, status=status.HTTP_200_OK)
