# Portainer

## Purpose

Provides a web interface for monitoring and managing the local Docker environment.

## Files

- `compose.yml` — Docker Compose configuration
- `.env` — Local environment variables (not tracked)
- `.env.example` — Template for required environment variables

## Persistent Data

Stored in:

/srv/data/portainer

## Access

HTTPS:

https://hana:9443

(or via your Tailscale MagicDNS hostname)

## Notes

- Managed with Docker Compose.
- Configuration changes should be made in Git, then applied with `docker compose'.
