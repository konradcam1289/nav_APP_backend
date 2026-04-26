# Navigation Backend MVP

Backend API for beacon-driven messaging built with Django, DRF, JWT, OpenAPI, and PostgreSQL.

## Stack

- Django
- Django REST Framework
- Simple JWT
- drf-spectacular
- PostgreSQL

## Local setup

1. Start PostgreSQL:
   `docker compose up -d`
2. Install dependencies if needed:
   `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
3. Apply migrations:
   `.\.venv\Scripts\python.exe manage.py migrate`
4. Seed roles and demo data:
   `.\.venv\Scripts\python.exe manage.py seed_roles`
   `.\.venv\Scripts\python.exe manage.py seed_demo_data`
   `.\.venv\Scripts\python.exe manage.py seed_mobile_navigation`
5. Run server:
   `.\.venv\Scripts\python.exe manage.py runserver`

## Validation

- Run tests:
  `.\.venv\Scripts\python.exe manage.py test apps.api apps.navigation`
- Run config checks:
  `.\.venv\Scripts\python.exe manage.py check`
- Stop PostgreSQL:
  `docker compose down`

## Main endpoints

- `GET /api/health/`
- `POST /api/auth/token/`
- `POST /api/auth/token/refresh/`
- `GET /api/docs/`
- `GET /api/schema/`
- `GET /api/mobile/beacons/<beacon_code>/messages/`
- `GET /api/public/navigation/buildings/`
- `GET /api/public/navigation/buildings/<building_code>/`
- `GET/POST /api/staff/navigation/buildings/`
- `GET /api/staff/navigation/buildings/<building_code>/state/`
- `GET /api/staff/navigation/buildings/<building_code>/preview/`
- `GET /api/staff/navigation/buildings/<building_code>/validate-config/`
- `GET /api/staff/navigation/buildings/<building_code>/snapshots/`
- `POST /api/staff/navigation/buildings/<building_code>/publish-snapshot/`
- `POST /api/staff/navigation/buildings/<building_code>/rollback-snapshot/`
- `GET/POST /api/staff/navigation/beacons/`
- `GET/POST /api/staff/navigation/floors/`
- `GET/POST /api/staff/navigation/nodes/`
- `GET/POST /api/staff/navigation/edges/`
- `GET/POST /api/staff/navigation/points-of-interest/`
- `GET/POST /api/staff/navigation/qr-codes/`
- `GET/POST /api/staff/navigation/evacuation-alerts/`
- `POST /api/staff/navigation/evacuation-alerts/<id>/resolve/`
- `GET/POST /api/admin/beacons/`
- `GET/POST /api/admin/messages/`
- `GET/POST /api/admin/message-versions/`
- `POST /api/admin/message-versions/<id>/publish/`
- `GET/POST /api/admin/beacon-messages/`
- `GET /api/admin/audit-logs/`

## Demo users

- `admin / AdminPass123!`
- `editor / EditorPass123!`
- `publisher / PublisherPass123!`

## Notes

- Local config is read from `.env`.
- If PostgreSQL variables are removed from `.env`, backend falls back to SQLite.
- Snapshot publish includes `release_notes` diff vs previous published version.
- Snapshot publish is blocked when integrity blockers exist (e.g. active beacon without MAC).
