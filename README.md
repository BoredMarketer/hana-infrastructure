# Hana Homelab

## Overview

This repository contains the configuration, documentation, and operational scripts for the **Hana** Ubuntu Server 26.04 LTS homelab.

The homelab follows a **Docker-first** architecture with Git-managed infrastructure, comprehensive documentation, and private management services.

---

## Directory Layout

| Directory | Purpose |
|-----------|---------|
| `/srv/backups` | Backup storage |
| `/srv/compose` | Docker Compose projects |
| `/srv/data` | Persistent application data |
| `/srv/docs` | Documentation |
| `/srv/downloads` | Temporary downloads |
| `/srv/scripts` | Operational and automation scripts |
| `/srv/shared` | Shared user files |

---

## Deployed Services

| Service | Status | Port |
|---------|:------:|-----:|
| Portainer | ✅ | 9443 |
| Homepage | ✅ | 3000 |
| Beszel | ✅ | 8090 |
| Uptime Kuma | ✅ | 3001 |
| PostgreSQL (TimescaleDB) | ✅ | Internal Docker Network |
| Diun | ✅ | Internal Docker Network |
| Samba | ✅ | 445 |

---

## Operational Scripts

Scripts are stored in:

```text
/srv/scripts
```

| Script | Purpose |
|--------|---------|
| `login-status.sh` | Displays a homelab operational summary. |

---

## Documentation

| Topic | Location |
|-------|----------|
| Database | `/srv/docs/database` |
| Infrastructure | `/srv/docs/infrastructure` |
| Inventory | `/srv/docs/inventory` |
| Networking | `/srv/docs/networking` |
| Services | `/srv/docs/services` |

---

## Infrastructure Principles

- Docker-first deployment
- Git as the source of truth
- Explicit image version pinning
- One Compose project per application
- One runtime data directory per application
- Private management services
- User services exposed only through approved architecture
- Configuration stored under `/srv/compose`
- Runtime data stored under `/srv/data`

---

## Current Implementation Status

### Completed

- Docker Engine
- Docker Compose
- Docker log rotation
- Git repository
- Portainer
- Homepage
- Beszel
- Uptime Kuma
- Shared PostgreSQL (TimescaleDB)
- Diun
- Operational login dashboard (manual)

### Planned

- Samba
- OpenSSH SFTP
- Cloudflare Tunnel
- Nextcloud
- Restic backups
