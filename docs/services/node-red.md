# Node-RED

## Purpose

Node-RED orchestrates home-energy telemetry collection and processing.

It receives inverter data, merges and normalizes telemetry, and writes measurements to InfluxDB.

## Deployment

- Compose project: `/srv/compose/node-red`
- Container: `node-red`
- Image: `nodered/node-red:5.0.1`
- Host port: `1880`
- Container port: `1880`
- Docker network: `homelab`

## Main Data

Persistent Node-RED data is stored under:

```text
/srv/data/node-red
```

Important content includes:

- `flows.json`
- Credential data
- Installed Node-RED modules
- Runtime configuration

## Dependencies

- Deye cloud API
- InfluxDB
- Docker
- Network and DNS connectivity

## Operations

```bash
cd /srv/compose/node-red
sudo docker compose ps
sudo docker compose logs --tail=200 node-red
sudo docker compose restart
curl -I http://127.0.0.1:1880
```

## Security

- Keep credential files and API secrets outside Git.
- Do not expose the Node-RED editor publicly.
- Preserve the current LAN and Tailnet access model.

## Backup

Back up:

- `/srv/compose/node-red`
- `/srv/data/node-red`

The persistent data directory is required to restore flows and credentials.

## Restore

1. Restore the Compose project.
2. Restore `/srv/data/node-red`.
3. Confirm ownership and permissions.
4. Start the container.
5. Verify telemetry reaches InfluxDB.

## Last Updated

2026-07-24
