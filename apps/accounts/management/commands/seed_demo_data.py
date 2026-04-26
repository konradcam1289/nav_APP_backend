from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand

from apps.accounts.roles import ROLE_ADMIN, ROLE_EDITOR, ROLE_PUBLISHER
from apps.audit.models import AuditLog
from apps.beacons.models import Beacon, BeaconMessage
from apps.messaging.models import Message, MessageVersion


class Command(BaseCommand):
    help = 'Seed demo users, roles, and sample MVP data for local testing.'

    def handle(self, *args, **options):
        roles = {
            ROLE_ADMIN: ('admin', 'AdminPass123!'),
            ROLE_EDITOR: ('editor', 'EditorPass123!'),
            ROLE_PUBLISHER: ('publisher', 'PublisherPass123!'),
        }

        users = {}
        for role_name, (username, password) in roles.items():
            group, _ = Group.objects.get_or_create(name=role_name)
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': f'{username}@local.test',
                    'is_staff': role_name == ROLE_ADMIN,
                    'is_superuser': role_name == ROLE_ADMIN,
                },
            )
            if created:
                user.set_password(password)
                user.save()
            group.user_set.add(user)
            users[role_name] = user

        beacon, _ = Beacon.objects.get_or_create(
            code='BEACON-001',
            defaults={
                'name': 'Entrance Beacon',
                'description': 'Demo entrance beacon',
                'is_active': True,
            },
        )
        message, _ = Message.objects.get_or_create(
            title='Welcome Message',
            defaults={
                'status': Message.STATUS_PUBLISHED,
                'created_by': users[ROLE_EDITOR],
            },
        )
        version, _ = MessageVersion.objects.get_or_create(
            message=message,
            version_number=1,
            defaults={
                'headline': 'Welcome',
                'content': 'Welcome to the navigation app demo.',
                'is_published': True,
                'created_by': users[ROLE_EDITOR],
            },
        )
        if message.current_version_id != version.id or message.status != Message.STATUS_PUBLISHED:
            message.current_version = version
            message.status = Message.STATUS_PUBLISHED
            message.save(update_fields=['current_version', 'status', 'updated_at'])

        BeaconMessage.objects.get_or_create(
            beacon=beacon,
            message=message,
            version=version,
            defaults={
                'is_active': True,
                'priority': 10,
            },
        )

        AuditLog.objects.get_or_create(
            actor=users[ROLE_ADMIN],
            action='seed.demo',
            entity_type='Beacon',
            entity_id=str(beacon.pk),
            defaults={
                'actor_role': ROLE_ADMIN,
                'metadata': {'seeded': True},
            },
        )

        self.stdout.write(self.style.SUCCESS('Demo data created/verified.'))
        self.stdout.write('Users: admin / AdminPass123!, editor / EditorPass123!, publisher / PublisherPass123!')
        self.stdout.write('Beacon code: BEACON-001')
