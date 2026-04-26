from django.utils import timezone
from django.db.models import Q
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import (
	HasBackendRole,
	IsAdminRole,
	IsEditorOrAdminRole,
	IsPublisherOrAdminRole,
)
from apps.accounts.roles import ROLE_ADMIN, get_user_role_names, user_has_any_role
from apps.audit.models import AuditLog
from apps.beacons.models import Beacon, BeaconMessage
from apps.messaging.models import Message, MessageVersion

from .serializers import (
	AuditLogSerializer,
	BeaconMessageSerializer,
	BeaconSerializer,
	HealthSerializer,
	MessageSerializer,
	MessageVersionSerializer,
	MobileBeaconMessageSerializer,
)


def create_audit_log(*, actor, action, instance, metadata=None):
	role_names = sorted(get_user_role_names(actor))
	AuditLog.objects.create(
		actor=actor if actor and actor.is_authenticated else None,
		actor_role=role_names[0] if role_names else '',
		action=action,
		entity_type=instance.__class__.__name__,
		entity_id=str(instance.pk),
		metadata=metadata or {},
	)


class AuditLoggingMixin:
	audit_scope = 'object'

	def perform_create(self, serializer):
		instance = serializer.save(created_by=self.request.user) if 'created_by' in serializer.fields else serializer.save()
		create_audit_log(actor=self.request.user, action=f'{self.audit_scope}.create', instance=instance)

	def perform_update(self, serializer):
		instance = serializer.save()
		create_audit_log(actor=self.request.user, action=f'{self.audit_scope}.update', instance=instance)

	def perform_destroy(self, instance):
		create_audit_log(actor=self.request.user, action=f'{self.audit_scope}.delete', instance=instance)
		instance.delete()


class AdminBeaconViewSet(AuditLoggingMixin, viewsets.ModelViewSet):
	queryset = Beacon.objects.all()
	serializer_class = BeaconSerializer
	permission_classes = [IsAuthenticated, HasBackendRole]
	audit_scope = 'beacon'

	def get_permissions(self):
		if self.action in ('create', 'update', 'partial_update', 'destroy'):
			return [IsAuthenticated(), IsAdminRole()]
		return [permission() for permission in self.permission_classes]


class AdminMessageViewSet(AuditLoggingMixin, viewsets.ModelViewSet):
	queryset = Message.objects.select_related('current_version', 'created_by')
	serializer_class = MessageSerializer
	permission_classes = [IsAuthenticated, HasBackendRole]
	audit_scope = 'message'

	def get_permissions(self):
		if self.action in ('create', 'update', 'partial_update'):
			return [IsAuthenticated(), IsEditorOrAdminRole()]
		if self.action == 'destroy':
			return [IsAuthenticated(), IsAdminRole()]
		return [permission() for permission in self.permission_classes]

	def perform_update(self, serializer):
		new_status = serializer.validated_data.get('status', serializer.instance.status)
		if new_status in (Message.STATUS_PUBLISHED, Message.STATUS_ARCHIVED) and not user_has_any_role(self.request.user, (ROLE_ADMIN,)):
			raise PermissionDenied('Only Admin can change message status directly. Use publish action for release flow.')
		super().perform_update(serializer)


class AdminMessageVersionViewSet(AuditLoggingMixin, viewsets.ModelViewSet):
	queryset = MessageVersion.objects.select_related('message', 'created_by')
	serializer_class = MessageVersionSerializer
	permission_classes = [IsAuthenticated, HasBackendRole]
	audit_scope = 'message_version'

	def get_permissions(self):
		if self.action in ('create', 'update', 'partial_update'):
			return [IsAuthenticated(), IsEditorOrAdminRole()]
		if self.action == 'publish':
			return [IsAuthenticated(), IsPublisherOrAdminRole()]
		if self.action == 'destroy':
			return [IsAuthenticated(), IsAdminRole()]
		return [permission() for permission in self.permission_classes]

	def perform_update(self, serializer):
		if serializer.validated_data.get('is_published') and not user_has_any_role(self.request.user, (ROLE_ADMIN,)):
			raise PermissionDenied('Use the publish endpoint to publish a version.')
		super().perform_update(serializer)

	@action(detail=True, methods=['post'])
	def publish(self, request, pk=None):
		version = self.get_object()
		version.is_published = True
		version.save(update_fields=['is_published'])

		message = version.message
		message.current_version = version
		message.status = Message.STATUS_PUBLISHED
		message.save(update_fields=['current_version', 'status', 'updated_at'])

		create_audit_log(
			actor=request.user,
			action='message_version.publish',
			instance=version,
			metadata={'message_id': message.pk, 'version_number': version.version_number},
		)

		return Response(self.get_serializer(version).data, status=status.HTTP_200_OK)


class AdminBeaconMessageViewSet(AuditLoggingMixin, viewsets.ModelViewSet):
	queryset = BeaconMessage.objects.select_related('beacon', 'message', 'version')
	serializer_class = BeaconMessageSerializer
	permission_classes = [IsAuthenticated, HasBackendRole]
	audit_scope = 'beacon_message'

	def get_permissions(self):
		if self.action in ('create', 'update', 'partial_update'):
			return [IsAuthenticated(), IsPublisherOrAdminRole()]
		if self.action == 'destroy':
			return [IsAuthenticated(), IsAdminRole()]
		return [permission() for permission in self.permission_classes]


class AdminAuditLogViewSet(viewsets.ReadOnlyModelViewSet):
	queryset = AuditLog.objects.select_related('actor')
	serializer_class = AuditLogSerializer
	permission_classes = [IsAuthenticated, IsAdminRole]


class MobileBeaconMessagesView(GenericAPIView):
	permission_classes = []
	serializer_class = MobileBeaconMessageSerializer

	@extend_schema(
		parameters=[
			OpenApiParameter(name='beacon_code', location=OpenApiParameter.PATH, required=True, type=str),
		],
		responses=MobileBeaconMessageSerializer(many=True),
	)
	def get(self, request, beacon_code):
		now = timezone.now()
		queryset = (
			BeaconMessage.objects.select_related('beacon', 'message', 'version')
			.filter(
				beacon__code=beacon_code,
				beacon__is_active=True,
				is_active=True,
				version__is_published=True,
				message__status=Message.STATUS_PUBLISHED,
			)
			.filter(Q(starts_at__isnull=True) | Q(starts_at__lte=now))
			.filter(Q(ends_at__isnull=True) | Q(ends_at__gte=now))
			.order_by('-priority', '-created_at')
		)
		serializer = MobileBeaconMessageSerializer(queryset, many=True)
		return Response(serializer.data, status=status.HTTP_200_OK)


class HealthView(GenericAPIView):
	permission_classes = []
	serializer_class = HealthSerializer

	@extend_schema(responses=HealthSerializer)
	def get(self, request):
		return Response({'status': 'ok'}, status=status.HTTP_200_OK)
