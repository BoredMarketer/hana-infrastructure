# Homepage

## Purpose

Provides the primary dashboard for the homelab.

## Compose Project

`/srv/compose/homepage`

## Persistent Data

`/srv/data/homepage`

## Docker Network

`homelab`

## Image

`ghcr.io/gethomepage/homepage:v1.4.6`

## Host Port

| Port | Protocol | Purpose |
|------|----------|---------|
| 3000 | HTTP | Dashboard |

## Notes

- Docker socket mounted read-only.
- Host validation configured for `hana:3000`.
- Runtime configuration stored in `.env`.
