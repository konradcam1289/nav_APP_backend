from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.roles import ROLE_ADMIN, ROLE_EDITOR, ROLE_PUBLISHER
from apps.audit.models import AuditLog
from apps.beacons.models import Beacon, BeaconMessage
from apps.messaging.models import Message, MessageVersion


class ApiEndpointTests(APITestCase):
	@classmethod
	def setUpTestData(cls):
		cls.admin_group = Group.objects.create(name=ROLE_ADMIN)
		cls.editor_group = Group.objects.create(name=ROLE_EDITOR)
		cls.publisher_group = Group.objects.create(name=ROLE_PUBLISHER)

		cls.admin_user = User.objects.create_user(username='admin', password='AdminPass123!')
		cls.editor_user = User.objects.create_user(username='editor', password='EditorPass123!')
		cls.publisher_user = User.objects.create_user(username='publisher', password='PublisherPass123!')
		cls.viewer_user = User.objects.create_user(username='viewer', password='ViewerPass123!')

		cls.admin_group.user_set.add(cls.admin_user)
		cls.editor_group.user_set.add(cls.editor_user)
		cls.publisher_group.user_set.add(cls.publisher_user)

		cls.beacon = Beacon.objects.create(code='BEACON-001', name='Entrance Beacon')
		cls.message = Message.objects.create(
			title='Welcome Message',
			status=Message.STATUS_PUBLISHED,
			created_by=cls.editor_user,
		)
		cls.version = MessageVersion.objects.create(
			message=cls.message,
			version_number=1,
			headline='Welcome',
			content='Welcome to the app.',
			is_published=True,
			created_by=cls.editor_user,
		)
		cls.message.current_version = cls.version
		cls.message.save(update_fields=['current_version'])
		cls.assignment = BeaconMessage.objects.create(
			beacon=cls.beacon,
			message=cls.message,
			version=cls.version,
			starts_at=timezone.now() - timedelta(minutes=5),
			ends_at=timezone.now() + timedelta(minutes=30),
			priority=10,
		)

	def test_health_endpoint_is_public(self):
		response = self.client.get('/api/health/')
		self.assertEqual(response.status_code, status.HTTP_200_OK)
		self.assertEqual(response.json(), {'status': 'ok'})

	def test_jwt_token_endpoint_returns_tokens(self):
		response = self.client.post(
			'/api/auth/token/',
			{'username': 'admin', 'password': 'AdminPass123!'},
			format='json',
		)
		self.assertEqual(response.status_code, status.HTTP_200_OK)
		self.assertIn('access', response.data)
		self.assertIn('refresh', response.data)

	def test_admin_endpoint_requires_backend_role(self):
		self.client.force_authenticate(user=self.viewer_user)
		response = self.client.get('/api/admin/beacons/')
		self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

	def test_editor_can_create_message_and_audit_log_is_written(self):
		self.client.force_authenticate(user=self.editor_user)
		response = self.client.post(
			'/api/admin/messages/',
			{'title': 'Editor Created Message', 'status': Message.STATUS_DRAFT},
			format='json',
		)

		self.assertEqual(response.status_code, status.HTTP_201_CREATED)
		self.assertTrue(Message.objects.filter(title='Editor Created Message').exists())
		self.assertTrue(AuditLog.objects.filter(action='message.create').exists())

	def test_mobile_endpoint_returns_only_active_published_messages(self):
		self.client.force_authenticate(user=self.viewer_user)
		response = self.client.get(f'/api/mobile/beacons/{self.beacon.code}/messages/')

		self.assertEqual(response.status_code, status.HTTP_200_OK)
		self.assertEqual(len(response.data), 1)
		self.assertEqual(response.data[0]['beacon_code'], self.beacon.code)
		self.assertEqual(response.data[0]['message_title'], self.message.title)

	def test_editor_cannot_create_beacon_assignment(self):
		self.client.force_authenticate(user=self.editor_user)
		response = self.client.post(
			'/api/admin/beacon-messages/',
			{
				'beacon': self.beacon.pk,
				'message': self.message.pk,
				'version': self.version.pk,
				'priority': 5,
			},
			format='json',
		)

		self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

	def test_publisher_can_publish_message_version(self):
		draft_message = Message.objects.create(
			title='Draft Message',
			status=Message.STATUS_DRAFT,
			created_by=self.editor_user,
		)
		draft_version = MessageVersion.objects.create(
			message=draft_message,
			version_number=1,
			headline='Draft Headline',
			content='Draft content',
			is_published=False,
			created_by=self.editor_user,
		)

		self.client.force_authenticate(user=self.publisher_user)
		response = self.client.post(f'/api/admin/message-versions/{draft_version.pk}/publish/')

		draft_version.refresh_from_db()
		draft_message.refresh_from_db()
		self.assertEqual(response.status_code, status.HTTP_200_OK)
		self.assertTrue(draft_version.is_published)
		self.assertEqual(draft_message.current_version_id, draft_version.id)
		self.assertEqual(draft_message.status, Message.STATUS_PUBLISHED)
		self.assertTrue(AuditLog.objects.filter(action='message_version.publish').exists())

	def test_editor_cannot_publish_message_version(self):
		draft_message = Message.objects.create(
			title='Editor Draft Message',
			status=Message.STATUS_DRAFT,
			created_by=self.editor_user,
		)
		draft_version = MessageVersion.objects.create(
			message=draft_message,
			version_number=1,
			headline='Editor Draft',
			content='Draft content',
			created_by=self.editor_user,
		)

		self.client.force_authenticate(user=self.editor_user)
		response = self.client.post(f'/api/admin/message-versions/{draft_version.pk}/publish/')

		self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

	def test_admin_audit_logs_are_visible_only_for_admin(self):
		AuditLog.objects.create(
			actor=self.admin_user,
			actor_role=ROLE_ADMIN,
			action='manual.check',
			entity_type='Beacon',
			entity_id=str(self.beacon.pk),
		)

		self.client.force_authenticate(user=self.admin_user)
		response = self.client.get('/api/admin/audit-logs/')

		self.assertEqual(response.status_code, status.HTTP_200_OK)
		self.assertGreaterEqual(len(response.data), 1)
