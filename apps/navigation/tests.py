from django.contrib.auth.models import Group, User
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.roles import ROLE_ADMIN, ROLE_EDITOR, ROLE_PUBLISHER
from apps.audit.models import AuditLog
from apps.beacons.models import Beacon
from apps.navigation.models import Building, Floor, NavigationConfigSnapshot, NavigationNode


class NavigationApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_group = Group.objects.create(name=ROLE_ADMIN)
        cls.editor_group = Group.objects.create(name=ROLE_EDITOR)
        cls.publisher_group = Group.objects.create(name=ROLE_PUBLISHER)

        cls.admin_user = User.objects.create_user(username='admin_nav', password='AdminPass123!')
        cls.editor_user = User.objects.create_user(username='editor_nav', password='EditorPass123!')
        cls.publisher_user = User.objects.create_user(username='publisher_nav', password='PublisherPass123!')
        cls.viewer_user = User.objects.create_user(username='viewer_nav', password='ViewerPass123!')

        cls.admin_group.user_set.add(cls.admin_user)
        cls.editor_group.user_set.add(cls.editor_user)
        cls.publisher_group.user_set.add(cls.publisher_user)

        cls.building = Building.objects.create(code='BUILDING_MAIN', name='Urzad - Budynek Glowny')
        cls.floor = Floor.objects.create(building=cls.building, level=0, name='Parter')
        cls.node = NavigationNode.objects.create(floor=cls.floor, code='B1', name='Wejscie', x=0.5, y=0.8)
        cls.beacon = Beacon.objects.create(
            code='B1',
            name='Wejscie',
            mac_address='7C:D9:F4:08:E5:64',
            building=cls.building,
            node=cls.node,
        )

    def test_public_navigation_list_is_accessible_without_auth(self):
        response = self.client.get('/api/public/navigation/buildings/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_public_navigation_detail_returns_floor_structure(self):
        response = self.client.get(f'/api/public/navigation/buildings/{self.building.code}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['code'], self.building.code)
        self.assertEqual(response.data['floors'][0]['level'], 0)
        self.assertEqual(response.data['floors'][0]['beacons'][0]['mac_address'], '7C:D9:F4:08:E5:64')

    def test_staff_building_state_returns_operational_summary(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(f'/api/staff/navigation/buildings/{self.building.code}/state/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['building_code'], self.building.code)
        self.assertEqual(response.data['beacons_count'], 1)

    def test_staff_building_preview_returns_structure_and_warnings(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(f'/api/staff/navigation/buildings/{self.building.code}/preview/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['building']['code'], self.building.code)
        self.assertIn('warnings', response.data)

    def test_staff_navigation_requires_authentication(self):
        response = self.client.get('/api/staff/navigation/buildings/')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_staff_navigation_forbids_user_without_backend_role(self):
        self.client.force_authenticate(user=self.viewer_user)
        response = self.client.get('/api/staff/navigation/buildings/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_create_navigation_node(self):
        self.client.force_authenticate(user=self.editor_user)
        response = self.client.post(
            '/api/staff/navigation/nodes/',
            {
                'floor': self.floor.pk,
                'code': 'B2',
                'name': 'Rozwidlenie',
                'x': 0.5,
                'y': 0.4,
                'is_active': True,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(NavigationNode.objects.filter(code='B2', floor=self.floor).exists())
        self.assertTrue(AuditLog.objects.filter(action='navigation_node.create').exists())

    def test_viewer_cannot_create_navigation_node(self):
        self.client.force_authenticate(user=self.viewer_user)
        response = self.client.post(
            '/api/staff/navigation/nodes/',
            {
                'floor': self.floor.pk,
                'code': 'B3',
                'name': 'WC',
                'x': 0.1,
                'y': 0.4,
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_cannot_delete_navigation_node(self):
        self.client.force_authenticate(user=self.editor_user)
        response = self.client.delete(f'/api/staff/navigation/nodes/{self.node.pk}/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_delete_navigation_node(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.delete(f'/api/staff/navigation/nodes/{self.node.pk}/')
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_publisher_can_create_and_resolve_evacuation_alert(self):
        self.client.force_authenticate(user=self.publisher_user)
        create_response = self.client.post(
            '/api/staff/navigation/evacuation-alerts/',
            {
                'building': self.building.pk,
                'title': 'Alarm testowy',
                'message': 'Test alarmu',
            },
            format='json',
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        alert_id = create_response.data['id']
        resolve_response = self.client.post(f'/api/staff/navigation/evacuation-alerts/{alert_id}/resolve/')
        self.assertEqual(resolve_response.status_code, status.HTTP_200_OK)
        self.assertEqual(resolve_response.data['status'], 'resolved')

    def test_editor_cannot_create_evacuation_alert(self):
        self.client.force_authenticate(user=self.editor_user)
        response = self.client.post(
            '/api/staff/navigation/evacuation-alerts/',
            {
                'building': self.building.pk,
                'title': 'Editor alarm',
                'message': 'Niedozwolone',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_editor_can_create_navigation_beacon(self):
        self.client.force_authenticate(user=self.editor_user)
        response = self.client.post(
            '/api/staff/navigation/beacons/',
            {
                'code': 'B2',
                'name': 'Rozwidlenie',
                'mac_address': '7C:D9:F4:09:A6:DF',
                'building': self.building.pk,
                'node': self.node.pk,
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Beacon.objects.filter(code='B2').exists())

    def test_viewer_cannot_create_navigation_beacon(self):
        self.client.force_authenticate(user=self.viewer_user)
        response = self.client.post(
            '/api/staff/navigation/beacons/',
            {
                'code': 'B3',
                'name': 'WC',
                'mac_address': '7C:D9:F4:08:67:27',
                'building': self.building.pk,
                'node': self.node.pk,
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_publisher_can_publish_snapshot_and_list_versions(self):
        self.client.force_authenticate(user=self.publisher_user)
        publish_response = self.client.post(
            f'/api/staff/navigation/buildings/{self.building.code}/publish-snapshot/',
            {'note': 'Initial publish'},
            format='json',
        )
        self.assertEqual(publish_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(publish_response.data['version'], 1)
        self.assertIn('release_notes', publish_response.data)
        self.assertIn('summary', publish_response.data['release_notes'])

        list_response = self.client.get(f'/api/staff/navigation/buildings/{self.building.code}/snapshots/')
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 1)
        self.assertEqual(list_response.data[0]['version'], 1)

    def test_validate_config_reports_blocker_for_missing_mac(self):
        self.beacon.mac_address = ''
        self.beacon.save(update_fields=['mac_address'])

        self.client.force_authenticate(user=self.publisher_user)
        response = self.client.get(f'/api/staff/navigation/buildings/{self.building.code}/validate-config/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data['blockers']), 1)

    def test_publish_snapshot_is_blocked_when_missing_mac(self):
        self.beacon.mac_address = ''
        self.beacon.save(update_fields=['mac_address'])

        self.client.force_authenticate(user=self.publisher_user)
        response = self.client.post(
            f'/api/staff/navigation/buildings/{self.building.code}/publish-snapshot/',
            {'note': 'Should fail'},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('blockers', response.data)

    def test_editor_cannot_publish_snapshot(self):
        self.client.force_authenticate(user=self.editor_user)
        response = self.client.post(
            f'/api/staff/navigation/buildings/{self.building.code}/publish-snapshot/',
            {'note': 'Editor publish'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_rollback_snapshot(self):
        snapshot_payload = {
            'building': {
                'code': self.building.code,
                'name': self.building.name,
                'floors': [
                    {
                        'level': self.floor.level,
                        'name': self.floor.name,
                        'map_reference': self.floor.map_reference,
                        'nodes': [
                            {'code': 'B1', 'name': 'Wejscie', 'x': 0.5, 'y': 0.8},
                        ],
                        'edges': [],
                        'points_of_interest': [],
                        'beacons': [
                            {'code': 'B1', 'name': 'Wejscie', 'mac_address': '7C:D9:F4:08:E5:64', 'node_code': 'B1'},
                        ],
                    }
                ],
            }
        }
        NavigationConfigSnapshot.objects.create(
            building=self.building,
            version=1,
            payload=snapshot_payload,
            note='Seed snapshot',
            created_by=self.admin_user,
        )

        self.node.name = 'Zmiana testowa'
        self.node.save(update_fields=['name'])

        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            f'/api/staff/navigation/buildings/{self.building.code}/rollback-snapshot/',
            {'version': 1},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.node.refresh_from_db()
        self.assertEqual(self.node.name, 'Wejscie')
        self.assertTrue(AuditLog.objects.filter(action='navigation_building.rollback_snapshot').exists())
