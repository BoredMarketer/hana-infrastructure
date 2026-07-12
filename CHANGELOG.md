# Portainer

## Purpose

Provides Docker management through a web interface.

## Compose Project

`/srv/compose/portainer`

## Persistent Data

`/srv/data/portainer`

## Docker Network

`homelab`

## Image

`portainer/portainer-ce:2.27.9`

## Host Ports

| Port | Protocol | Purpose |
|------|----------|---------|
| 9000 | HTTP | Legacy interface |
| 9443 | HTTPS | Management UI |

## Notes

- Managed with Docker Compose.
- Docker socket mounted read-write.
- Runtime configuration stored in `.env`.
