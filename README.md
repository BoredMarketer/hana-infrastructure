# Homelab

## Overview

Ubuntu Server 26.04 LTS running a Docker-first homelab.

## Directory Layout

- compose/ — Docker Compose projects
- data/ — Runtime application data
- docs/ — Documentation
- scripts/ — Automation
- shared/ — Shared resources
- backups/ — Backup storage
- downloads/ — Temporary downloads

## Documentation

See the `docs/` directory for architecture, infrastructure, networking, operations, and service documentation.

## Services


| Service | Status | Port |
|---------|--------|-----:|
| Portainer | ✅ Deployed | 9443 |
| Homepage | ✅ Deployed | 3000 |
| Beszel | ✅ Deployed | 8090 |
| Uptime Kuma | ✅ Deployed | 3001 |
| PostgreSQL | Deployed |


- Deployed Diun for Docker image update monitoring (log-only notifications).
