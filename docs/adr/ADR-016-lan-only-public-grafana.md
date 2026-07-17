# ADR-016: LAN-Only Public Grafana

## Status

Accepted; implementation pending.

## Date

2026-07-17

## Context

Hana needs a separate Grafana role for current public energy and weather data.
It must never connect to the private home_energy bucket or share the local
administrator instance.

## Decision

Deploy a separate container named grafana-public using Grafana 13.0.3.

The instance uses:

- Compose project: /srv/compose/grafana-public
- Persistent data: /srv/data/grafana-public/data
- LAN address: http://192.168.254.138:3003
- Shared Docker network: homelab
- Dedicated provisioned dashboards and datasource

The instance is LAN-only. Cloudflare Tunnel, public DNS routing, TLS, and
reverse-proxy deployment remain outside this implementation.

## Data and Access Boundaries

The only datasource is home_public, using the dedicated read-only
hana-public-reader authorization.

The instance must not contain a datasource for home_energy.

Anonymous access is enabled with the Viewer role. User registration is
disabled. Administrative credentials remain root-owned and outside Git.

Provisioned dashboards are read-only and may show only current allowlisted
values from ADR-015.

## Temporary Version Pin

Grafana 13.1.0 is excluded because its InfluxDB backend can log decrypted
datasource credentials. A new 13.0.3 instance avoids that regression.

Review stable Grafana 13.2.x availability on 2026-07-31.

Before any internet exposure:

1. Upgrade public Grafana to a fixed stable release.
2. Verify InfluxDB queries no longer log decrypted credentials.
3. Rotate the hana-public-reader token.
4. Recreate the container to discard affected runtime logs.

## Implementation Stages

1. Create isolated Compose, provisioning, dashboard, and secret paths.
2. Provision only the home_public datasource.
3. Deploy on LAN port 3003 and verify anonymous Viewer access.
4. Build and verify the current-only public dashboard.
5. Prove the instance has no private datasource or private fields.
6. Document and commit the completed deployment.

## Consequences

The public dashboard can be developed safely without exposing Hana to the
internet or granting access to private telemetry.

The temporary version pin creates a required upgrade checkpoint before
Cloudflare deployment.

The separate data directory and datasource prevent changes to the local
administrator Grafana instance.

## Verification

Pending:

- Confirm only port 3003 on the LAN address is published.
- Confirm anonymous users receive Viewer access.
- Confirm the only datasource targets home_public.
- Confirm the datasource token cannot read home_energy.
- Confirm provisioned dashboards contain only approved current fields.
- Confirm local administrator Grafana remains healthy and unchanged.
