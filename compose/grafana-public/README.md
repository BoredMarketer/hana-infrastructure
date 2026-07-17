# Public Grafana

## Purpose

LAN-only Grafana instance for approved current public energy and weather data.

This instance is separate from the local administrator Grafana deployment.

## Exposure

LAN URL: `http://192.168.254.138:3003`

No Cloudflare Tunnel, public DNS route, TLS endpoint, or reverse proxy is
deployed in this stage.

## Version

Temporarily pinned to Grafana 13.0.3.

Review stable 13.2.x availability on 2026-07-31. Upgrade and rotate the
public-reader token before any internet exposure.

## Data Source

Provisioned datasource: `Public Home Data`

- UID: `home-public-influxdb`
- Bucket: `home_public`
- Authorization: read-only `hana-public-reader`
- No datasource for `home_energy`

Anonymous users receive the Viewer role. Account registration is disabled.

## Paths

- Compose: `/srv/compose/grafana-public`
- Data: `/srv/data/grafana-public/data`
- Secrets: `/srv/data/grafana-public/secrets/grafana.env`
- Dashboards: `/srv/compose/grafana-public/dashboards`

Secrets are root-owned, mode 0600, and excluded from Git.

## Administration

Validate or deploy with `sudo docker compose` because the secret file is
intentionally unreadable to non-root users.

The dashboard directory is mounted read-only and provisioned every 30 seconds.

## Dashboard

Provisioned dashboard: `Hana Home Energy`

- UID: `home-public-overview`
- Version: 4
- Refresh: one minute
- Default range: last two hours
- Panels: 13 current-value cards across five rows

Instantaneous solar and battery power are forced to watts.

System health converts the published boolean to a numeric display mapping.
No historical charts or private fields are included.
