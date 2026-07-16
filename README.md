cat >/srv/README.md <<'EOF'
# Hana Homelab

## Overview

This repository contains the configuration, documentation, and operational scripts for the **Hana** Ubuntu Server 26.04 LTS homelab.

The homelab follows a Docker-first architecture with Git-managed infrastructure, comprehensive documentation, and private management services.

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

| Service | Status | Port / Exposure |
|---------|:------:|-----------------|
| Portainer | ✅ | TCP 9443 |
| Homepage | ✅ | TCP 3000 |
| Beszel | ✅ | TCP 8090 |
| Uptime Kuma | ✅ | TCP 3001 |
| PostgreSQL (TimescaleDB) | ✅ | Internal Docker network |
| Diun | ✅ | Internal Docker network |
| Samba | ✅ | TCP 445 (LAN / Tailnet) |
| OpenSSH SFTP | ✅ | TCP 22 (LAN / Tailnet) |

---

## Operational Scripts

Scripts are stored in:

```text
/srv/scripts
