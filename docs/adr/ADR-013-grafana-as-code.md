# ADR-013: Grafana as Code

## Status

Accepted and implemented.

## Date

2026-07-17

## Context

Grafana 13.1.0 is the visualization layer for Hana's home-energy telemetry.
Its InfluxDB data source and dashboard provider were already provisioned from
files, but no dashboards had been created.

Inspection confirmed that no dashboard records existed, so there were no
legacy dashboards to export. Runtime data and secrets were already excluded
from Git.

## Decision

Grafana dashboards are managed as version-controlled JSON files under
`/srv/compose/grafana/dashboards`.

The directory is mounted read-only at `/var/lib/grafana/dashboards`. The
provider loads dashboards into the `Home Energy` folder and checks for changes
every 30 seconds.

Dashboard JSON is authoritative. Stable dashboard and data-source UIDs must be
used. Secrets, tokens, runtime databases, and application data must never be
embedded in dashboard JSON or committed to Git.

## Initial Dashboard

The initial managed dashboard is `Home Energy — Local Overview`, with stable
UID `home-energy-local-overview`.

It displays PV generation, battery state of charge, battery direction, battery
power, household load, current Open-Meteo temperature, heat index, wet-bulb
temperature, and telemetry freshness.

Grid import and export are omitted.

Weather panels explicitly select current records from Open-Meteo. Battery
direction uses signed `battery_power_w`: values above 25 W indicate
discharging, values below -25 W indicate charging, and values within the
25 W deadband indicate idle.

## Access

Grafana remains LAN-only at `192.168.254.138:3002`.

Remote administration may use SSH local-port forwarding over Tailscale. This
does not expose Grafana to the Internet.

Cloudflare, public data publication, additional Grafana containers, reverse
proxies, and public authentication are outside ADR-013.

## Workflow

Every dashboard change must be made in JSON, validated with `jq`, loaded
through provisioning, visually verified, documented, and committed to Git.

Before recovery or rebuild testing, create a consistent backup of Grafana's
runtime database.

## Consequences

Dashboard configuration is reviewable, reproducible, and separated from
runtime state and secrets. UI experiments must be deliberately transferred
into JSON before they become authoritative.

## Verification

Completed:

- Confirmed there were no dashboards to export.
- Created and integrity-checked a pre-change SQLite backup.
- Created the initial dashboard as JSON.
- Confirmed Grafana recognized the dashboard as provisioned.
- Confirmed host and container dashboard checksums matched.
- Visually verified all panels and queries.
- Rebuilt Grafana with a clean temporary data volume.
- Verified datasource and dashboard provisioning from managed files.
- Confirmed production Grafana remained healthy and uninterrupted.
