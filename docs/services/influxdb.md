# InfluxDB

## Purpose

InfluxDB stores Hana's home-energy, weather, forecast, and publication time-series data.

## Deployment

- Compose project: `/srv/compose/influxdb`
- Container: `influxdb`
- Image: `influxdb:2.8.0`
- Host port: `8086`
- Container port: `8086`
- Docker network: `homelab`

## Main Data

Primary organization:

```text
hana
```

Primary energy bucket:

```text
home_energy
```

Additional buckets may be used for sanitized public data.

## Dependencies

- Docker
- Node-RED telemetry collection
- Weather collector
- Battery forecast service
- Public-data publisher
- Grafana
- Energy Assistant

## Operations

```bash
cd /srv/compose/influxdb
sudo docker compose ps
sudo docker compose logs --tail=200 influxdb
curl http://127.0.0.1:8086/health
```

## Security

Use separate tokens with least-privilege permissions for:

- Data writers
- Private Grafana
- Public Grafana
- Energy Assistant
- Publication services

Tokens and initial credentials must remain outside Git.

## Backup

Back up:

- `/srv/compose/influxdb`
- `/srv/data/influxdb`

Use an InfluxDB-native backup before major upgrades or migrations.

## Restore

1. Restore the Compose project.
2. Restore the InfluxDB data or native backup.
3. Start InfluxDB.
4. Verify organizations, buckets, authorizations, and dependent services.

## Last Updated

2026-07-24
