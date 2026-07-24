# Dashboard API

## Purpose

Serves the approved public JSON status endpoint used by the public dashboard and Energy Assistant.

## Deployment

- Compose: `/srv/compose/dashboard-api`
- Container: `dashboard-api`
- Local endpoint: `http://127.0.0.1:8091`
- Status path: `/api/v1/status.json`

## Main Files

- `/srv/compose/dashboard-api/compose.yml`
- `/srv/compose/dashboard-api/nginx/default.conf`
- `/srv/scripts/home-energy/api/export-status.py`

## Operations

```bash
cd /srv/compose/dashboard-api
sudo docker compose ps
sudo docker compose logs --tail=200
curl http://127.0.0.1:8091/api/v1/status.json
systemctl status hana-dashboard-api.timer
```

## Security

Publish only sanitized, approved data.

## Backup

Back up `/srv/compose/dashboard-api` and `/srv/scripts/home-energy/api`.

## Last Updated

2026-07-24
