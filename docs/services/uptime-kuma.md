# Uptime Kuma

## Purpose

Monitors the availability of homelab services.

## Compose Project

/srv/compose/uptime-kuma

## Runtime Data

/srv/data/uptime-kuma

## Ports

| Port | Purpose |
|------|---------|
| 3001 | Web interface |

## Backups

Yes

## Dependencies

- Docker Engine
- Docker Compose
- homelab Docker network

## Docker Container Monitoring

Configured: 2026-12-11

Uptime Kuma monitors Docker containers through a restricted
Docker socket proxy.

### Deployment

- Compose directory: /srv/compose/uptime-kuma
- Configuration: compose.override.yml
- Proxy container: docker-socket-proxy
- Proxy image: tecnativa/docker-socket-proxy
- Image pinned by immutable SHA-256 digest
- Dedicated network: uptime-kuma_monitoring-private
- Network isolation: internal
- Published proxy ports: none

### Docker Host Configuration

- Friendly name: Hana Docker
- Connection type: TCP/HTTP
- Endpoint: http://docker-socket-proxy:2375

### Security

The Docker socket is mounted into the proxy, not Uptime Kuma.
Container inspection, API ping and version access are enabled.
POST operations are disabled.

Container inspection may expose sensitive Docker metadata.
Do not expose the proxy through published ports, Cloudflare,
Tailscale Serve or the shared homelab network.

### Verification

- Internal network isolation: Passed
- No published proxy ports: Passed
- Docker API ping: HTTP 200
- Bichon container inspection: HTTP 200
- Container stop request: HTTP 403
- Uptime Kuma health: Healthy
- Bichon monitoring: Operational

### Administration

Validate configuration:

    cd /srv/compose/uptime-kuma
    sudo docker compose config --quiet

Check service status:

    sudo docker compose ps

The Compose override is loaded automatically by Docker Compose.
Preserve it when restoring or migrating Uptime Kuma.

Container monitoring does not independently verify application
functionality, email synchronization or archive integrity.
