# Diun

## Purpose

Monitors Docker container images for new releases.

## Compose Project

`/srv/compose/diun`

## Runtime Data

`/srv/data/diun`

## Image

`crazymax/diun:4.30.0`

## Docker Network

`homelab`

## Monitoring Policy

Only containers with the label:

```yaml
diun.enable: "true"
```

are monitored.

## Notifications

Current configuration:

- Log only

Future enhancement:

- Display update summary when logging in via SSH.

## Schedule

Runs daily at 06:00 Asia/Manila.

