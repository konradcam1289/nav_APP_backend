from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from apps.accounts.roles import BACKEND_ROLES


class Command(BaseCommand):
    help = 'Create default backend roles: Admin, Editor, Publisher.'

    def handle(self, *args, **options):
        for role_name in BACKEND_ROLES:
            Group.objects.get_or_create(name=role_name)
        self.stdout.write(self.style.SUCCESS('Roles created/verified: Admin, Editor, Publisher'))
