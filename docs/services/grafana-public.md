# Grafana Public

## Purpose

Grafana Public provides a limited dashboard intended for approved public-facing home-energy information.

## Deployment

- Compose project: `/srv/compose/grafana-public`
- Container: `grafana-public`
- Image: `grafana/grafana:13.0.3`
- Docker network: `homelab`
- No direct host port is published

Public access is provided through the approved publication path and Cloudflare Tunnel.

## Main Files

- `/srv/compose/grafana-public/compose.yml`
- `/srv/compose/grafana-public/provisioning/datasources/influxdb.yml`
- `/srv/compose/grafana-public/provisioning/dashboards/home-public.yml`
- `/srv/compose/grafana-public/dashboards/home-public-overview.json`

## Dependencies

- InfluxDB
- Public-data publication layer
- Cloudflared
- Read-only public-data credentials

## Operations

```bash
cd /srv/compose/grafana-public
sudo docker compose ps
sudo docker compose logs --tail=200 grafana-public
sudo docker compose restart
```

## Security

The public instance must expose only deliberately approved data.

Do not publish:

- Administrative interfaces
- Internal credentials
- Private historical data
- Unapproved grid import or export data

## Backup

Back up:

- `/srv/compose/grafana-public`
- `/srv/data/grafana-public`

## Restore

1. Restore the Compose project and data directory.
2. Restore the read-only datasource credentials.
3. Start the container.
4. Verify access through Cloudflare Tunnel.

## Last Updated

2026-07-24
