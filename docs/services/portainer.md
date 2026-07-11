# Portainer

## Purpose

Provides a web interface for monitoring and managing the local Docker environment.

## Compose Project

`/srv/compose/portainer`

## Persistent Data

`/srv/data/portainer`

## Network

`homelab`

## Host Ports

| Port | Purpose |
|------|---------|
| 9000 | Legacy HTTP interface |
| 9443 | HTTPS management interface |

## Image

`portainer/portainer-ce:2.27.9`

## Notes

Portainer is deployed using Docker Compose.

The Docker socket is mounted read-only. Infrastructure changes should be made through Docker Compose and committed to Git rather than managed directly through the Portainer UI.
- Managed using Docker Compose.
- Configuration is version controlled in Git.
- Runtime data is stored under `/srv/data/portainer`.
