# Grafana

## Purpose

Grafana provides Hana's private operational and home-energy dashboards.

## Deployment

- Compose project: `/srv/compose/grafana`
- Container: `grafana`
- Image: `grafana/grafana:13.1.0`
- Host port: `3002`
- Container port: `3000`
- Docker network: `homelab`

## Main Files

- `/srv/compose/grafana/compose.yml`
- `/srv/compose/grafana/provisioning/datasources/influxdb.yml`
- `/srv/compose/grafana/provisioning/dashboards/home-energy.yml`
- `/srv/compose/grafana/dashboards`

Provisioned dashboards include:

- Home Energy Local Overview
- Home Energy Analytics
- Home Comprehensive Analytics
- Home Weather Analytics
- Home Battery Forecast
- Home Household Usage

## Dependencies

- InfluxDB
- Docker
- Provisioned dashboard JSON files
- Read-only Grafana InfluxDB credentials

## Operations

```bash
cd /srv/compose/grafana
sudo docker compose ps
sudo docker compose logs --tail=200 grafana
sudo docker compose restart
curl -I http://127.0.0.1:3002
```

## Backup

Back up:

- `/srv/compose/grafana`
- `/srv/data/grafana`

Dashboard JSON and provisioning files are the preferred source of truth.

## Restore

1. Restore the Compose project and Grafana data.
2. Confirm the InfluxDB datasource credentials.
3. Run `sudo docker compose up -d`.
4. Verify all provisioned dashboards load.

## Last Updated

2026-07-24
