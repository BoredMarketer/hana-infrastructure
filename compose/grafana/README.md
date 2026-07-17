# Grafana

## Purpose

Operational visualization and dashboards for the Hana homelab.

The initial workload is the Deye home-energy telemetry platform.

## Image

```text
grafana/grafana:13.1.0
```

## Compose Project

```text
/srv/compose/grafana
```

## Persistent Data

```text
/srv/data/grafana/data
```

Runtime secrets:

```text
/srv/data/grafana/secrets/grafana.env
```

## Network

Grafana joins the external Docker network:

```text
homelab
```

InfluxDB is reached internally at:

```text
http://influxdb:8086
```

## Exposure

Grafana is currently bound only to Hana's LAN address:

```text
http://192.168.254.138:3002
```

Grafana is not bound to all host interfaces.

The planned remote-access route is:

```text
Internet
  -> Cloudflare Tunnel
  -> Caddy
  -> Grafana
```

Anonymous access and public account registration are disabled.

## Data Source

Provisioned data source:

```text
Home Energy InfluxDB
```

Configuration:

- InfluxDB 2.x
- Flux query language
- Organization: `hana`
- Bucket: `home_energy`
- Dedicated read-only authorization

## Dashboard Provisioning

Dashboard JSON files:

```text
/srv/compose/grafana/dashboards
```

Provisioning definitions:

```text
/srv/compose/grafana/provisioning
```

## Administration

Start or update:

```bash
docker compose \
  --project-directory /srv/compose/grafana \
  --env-file /srv/compose/grafana/.env \
  -f /srv/compose/grafana/compose.yml \
  up -d
```

View status:

```bash
docker compose \
  --project-directory /srv/compose/grafana \
  --env-file /srv/compose/grafana/.env \
  -f /srv/compose/grafana/compose.yml \
  ps
```

View logs:

```bash
docker logs grafana
```

The administrator password is stored only in:

```text
/srv/data/grafana/secrets/grafana.env
```
