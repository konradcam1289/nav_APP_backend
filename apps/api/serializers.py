from django.db.models import Max
from rest_framework import serializers

from apps.audit.models import AuditLog
from apps.beacons.models import Beacon, BeaconMessage
from apps.messaging.models import Message, MessageVersion


class BeaconSerializer(serializers.ModelSerializer):
    class Meta:
        model = Beacon
        fields = '__all__'


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = '__all__'
        read_only_fields = ('created_by', 'current_version')


class MessageVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageVersion
        fields = '__all__'
        read_only_fields = ('created_by',)

    def validate(self, attrs):
        message = attrs.get('message') or getattr(self.instance, 'message', None)
        version_number = attrs.get('version_number')
        if message and not version_number:
            max_version = message.versions.aggregate(max_v=Max('version_number'))['max_v'] or 0
            attrs['version_number'] = max_version + 1
        return attrs


class BeaconMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = BeaconMessage
        fields = '__all__'

    def validate(self, attrs):
        message = attrs.get('message') or getattr(self.instance, 'message', None)
        version = attrs.get('version') or getattr(self.instance, 'version', None)
        if message and version and version.message_id != message.id:
            raise serializers.ValidationError({'version': 'Selected version must belong to the selected message.'})
        return attrs


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = '__all__'


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()


class MobileBeaconMessageSerializer(serializers.ModelSerializer):
    header = serializers.CharField(source='version.headline', read_only=True)
    body = serializers.CharField(source='version.content', read_only=True)

    class Meta:
        model = BeaconMessage
        fields = ('id', 'header', 'body', 'priority')
