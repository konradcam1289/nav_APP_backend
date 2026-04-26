from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.beacons.models import Beacon, BeaconMessage
from apps.messaging.models import Message, MessageVersion
from apps.navigation.models import (
    Building,
    Floor,
    NavigationEdge,
    NavigationNode,
    PointOfInterest,
    QRCode,
)


class Command(BaseCommand):
    help = 'Seeds navigation structure that mirrors the current Android app (T-layout, 4 beacons).'

    def handle(self, *args, **options):
        building, _ = Building.objects.get_or_create(
            code='MAIN',
            defaults={'name': 'Urząd Gminy', 'is_active': True},
        )
        if building.name != 'Urząd Gminy':
            building.name = 'Urząd Gminy'
            building.save(update_fields=['name', 'updated_at'])

        floor, _ = Floor.objects.get_or_create(
            building=building,
            level=0,
            defaults={'name': 'Parter'},
        )

        nodes_data = [
            ('B1', 'Wejście',     0.50, 0.86),
            ('B2', 'Rozwidlenie', 0.50, 0.42),
            ('B3', 'WC',          0.10, 0.42),
            ('B4', 'Sekretariat', 0.90, 0.42),
        ]
        nodes = {}
        for code, name, x, y in nodes_data:
            node, created = NavigationNode.objects.get_or_create(
                floor=floor,
                code=code,
                defaults={'name': name, 'x': x, 'y': y, 'is_active': True},
            )
            if not created and node.name != name:
                node.name = name
                node.x = x
                node.y = y
                node.save(update_fields=['name', 'x', 'y', 'updated_at'])
            nodes[code] = node

        beacon_data = [
            ('B1', 'Wejście',     '7C:D9:F4:08:E5:64'),
            ('B2', 'Rozwidlenie', '7C:D9:F4:09:A6:DF'),
            ('B3', 'WC',          '7C:D9:F4:08:67:27'),
            ('B4', 'Sekretariat', '7C:D9:F4:07:23:71'),
        ]
        for code, name, mac in beacon_data:
            beacon, _ = Beacon.objects.get_or_create(
                code=code,
                defaults={
                    'name': name,
                    'mac_address': mac,
                    'building': building,
                    'node': nodes[code],
                    'is_active': True,
                },
            )
            changed = False
            if beacon.mac_address != mac:
                beacon.mac_address = mac
                changed = True
            if beacon.building_id != building.id:
                beacon.building = building
                changed = True
            if beacon.node_id != nodes[code].id:
                beacon.node = nodes[code]
                changed = True
            if not beacon.is_active:
                beacon.is_active = True
                changed = True
            if changed:
                beacon.save(update_fields=['mac_address', 'building', 'node', 'is_active', 'updated_at'])

        poi_data = [
            ('poi-sekretariat', 'Sekretariat', 'B4', 'sekretariat-qr-001'),
            ('poi-wc',          'WC',          'B3', 'wc-qr-001'),
            ('poi-wejscie',     'Wyjście',     'B1', 'wejscie-qr-001'),
        ]
        for code, name, node_code, qr_uuid in poi_data:
            poi, _ = PointOfInterest.objects.get_or_create(
                floor=floor,
                code=code,
                defaults={'name': name, 'node': nodes[node_code], 'is_public': True},
            )
            if poi.name != name:
                poi.name = name
                poi.save(update_fields=['name', 'updated_at'])
            QRCode.objects.get_or_create(
                poi=poi,
                code_value=qr_uuid,
                defaults={'is_active': True},
            )

        edges_data = [
            ('B1', 'B2', Decimal('4.00'),
             'Idź cztery metry prosto do rozwidlenia.',
             'IDŹ PROSTO\n4m do Rozwidlenia'),
            ('B2', 'B1', Decimal('4.00'),
             'Rozwidlenie. Idź prosto do wyjścia.',
             'POWRÓT:\nIdź prosto'),
            ('B2', 'B3', Decimal('7.00'),
             'Zatrzymaj się. Rozwidlenie. Skręć w prawo do toalety.',
             'SKRĘĆ W PRAWO\n7m do WC'),
            ('B3', 'B2', Decimal('7.00'),
             'Idź prosto do rozwidlenia.',
             'IDŹ DO\nROZWIDLENIA'),
            ('B2', 'B4', Decimal('4.00'),
             'Zatrzymaj się. Rozwidlenie. Skręć w lewo do sekretariatu.',
             'SKRĘĆ W LEWO\n4m do Sekr.'),
            ('B4', 'B2', Decimal('4.00'),
             'Idź prosto do rozwidlenia.',
             'IDŹ DO\nROZWIDLENIA'),
        ]
        for from_code, to_code, distance_m, voice, visual in edges_data:
            NavigationEdge.objects.get_or_create(
                floor=floor,
                from_node=nodes[from_code],
                to_node=nodes[to_code],
                defaults={
                    'distance_m': distance_m,
                    'voice_instruction': voice,
                    'visual_instruction': visual,
                    'is_active': True,
                },
            )

        msg, _ = Message.objects.get_or_create(
            title='Ogłoszenie testowe',
            defaults={'status': Message.STATUS_PUBLISHED},
        )
        version, _ = MessageVersion.objects.get_or_create(
            message=msg,
            version_number=1,
            defaults={
                'headline': 'Ogłoszenie',
                'content': 'Urząd czynny w godzinach 8-16.',
                'is_published': True,
            },
        )
        if not version.is_published:
            version.is_published = True
            version.save(update_fields=['is_published'])
        if msg.status != Message.STATUS_PUBLISHED or msg.current_version_id != version.id:
            msg.status = Message.STATUS_PUBLISHED
            msg.current_version = version
            msg.save(update_fields=['status', 'current_version', 'updated_at'])

        beacon_b1 = Beacon.objects.get(code='B1')
        BeaconMessage.objects.get_or_create(
            beacon=beacon_b1,
            message=msg,
            version=version,
            defaults={'priority': 1, 'is_active': True},
        )

        self.stdout.write(self.style.SUCCESS(
            'Dane testowe: budynek MAIN, 4 węzły, 6 krawędzi, 3 POI, 3 QR kody, 1 wiadomość na B1.'
        ))
