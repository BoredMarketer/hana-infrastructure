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

### Managed Dashboards

`Home Energy — Local Overview` is provisioned from
`dashboards/home-energy-local-overview.json`.

Its stable UID is `home-energy-local-overview`. The JSON file is authoritative
and must be validated, visually verified, documented, and committed to Git.

The dashboard shows PV generation, battery state and power, household load,
current Open-Meteo temperature, heat index, wet-bulb temperature, and telemetry
freshness. Grid import and export are intentionally omitted.

PV generation and household load are always displayed in watts. Panels are
organized into battery, current power and temperature, and weather and
telemetry rows.

`Home Weather Analytics` is provisioned from
`dashboards/home-weather-analytics.json`, with stable UID
`home-weather-analytics`.

It displays current Open-Meteo conditions, 72-hour temperature and rain
forecasts, and a three-day daily forecast. Cloud cover and solar radiation are
given a full-width top panel because they are primary inputs for anticipating
PV generation.

`Home Energy Analytics` is provisioned from
`dashboards/home-energy-analytics.json`, with stable UID
`home-energy-analytics`.

It provides AC-side supply and consumption analysis, daily inverter counters,
battery history, and balanced daily household source attribution. The source
attribution classifies household energy as PV Direct, Battery Supply, or Grid
Supply without counting PV stored in the battery twice.

Grid export is omitted because the installation does not sell energy back to
the grid.

`Home Energy Comprehensive Analytics` is provisioned from
`dashboards/home-comprehensive-analytics.json`, with stable UID
`home-comprehensive-analytics`.

It combines energy-system health, current power and battery state, AC supply
and household consumption, solar irradiance, battery history, and daily
household energy-source attribution. Temperature and rain analysis remain in
the separate Weather Analytics dashboard.

Energy Independence is displayed as a single percentage based on the share of
daily household consumption not supplied by direct grid import.

`Home Battery Forecast` is provisioned from
`dashboards/home-battery-forecast.json`, with stable UID
`home-battery-forecast`.

It displays the current battery state, operating mode, forecast confidence,
learning coverage, policy-aware time to the 30% reserve, PV-only time to full,
battery SOC history, and forecast history. Forecasts are advisory and do not
control the inverter or battery.

The model requires accumulated household-load history and local PV calibration.
Low confidence is expected during the initial learning period. The first
meaningful calibration review is scheduled after seven complete days of data,
around 2026-07-24. Until that review, its calculations and approved version-2
layout should remain unchanged.

### Known Grafana 13.1.0 Logging Issue

Grafana 13.1.0 has an upstream regression that causes the InfluxDB backend
plugin to write debug query records even when normal logging is set to `info`.
Those records can include decrypted datasource credentials.

Do not copy or share raw Grafana Flux query logs. Upgrade to a stable Grafana
13.2.x release containing the upstream fix when available, then rotate the
Grafana InfluxDB read-only authorization and recreate the Grafana container to
discard affected container logs.

The provider checks for file changes every 30 seconds. Dashboard files are
mounted read-only inside the container.

### Remote Administration

When outside the LAN, forward local port 3002 to
`192.168.254.138:3002` through SSH over Tailscale. Grafana is then available at
`http://127.0.0.1:3002`.

This administrative tunnel does not expose Grafana publicly.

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
