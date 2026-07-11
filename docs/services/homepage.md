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
| 3000 | HTTP | Homepage dashboard |

## Environment Variables

| Variable | Value |
|----------|-------|
| TZ | Asia/Manila |
| PUID | 1000 |
| PGID | 1000 |
| HOMEPAGE_ALLOWED_HOSTS | hana:3000 |
