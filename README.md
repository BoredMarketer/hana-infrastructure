# Hana Homelab

## Overview

This repository contains the configuration, documentation, and operational scripts for the **Hana** Ubuntu Server 26.04 LTS homelab.

Hana follows a Docker-first architecture with Git-managed infrastructure, persistent application data under `/srv/data`, and private-by-default network exposure.

---

## Directory Layout

| Directory | Purpose |
|-----------|---------|
| `/srv/backups` | Backup staging and repositories |
| `/srv/compose` | Docker Compose projects |
| `/srv/data` | Persistent application data |
| `/srv/docs` | Infrastructure and service documentation |
| `/srv/downloads` | Temporary downloads |
| `/srv/scripts` | Operational and automation scripts |
| `/srv/shared` | Canonical shared user files |

---

## Deployed Services

| Service | Status | Port or Exposure |
|---------|:------:|------------------|
| Portainer | ✅ | TCP 9443; LAN and Tailnet |
| Homepage | ✅ | TCP 3000; LAN and Tailnet |
| Beszel | ✅ | TCP 8090; LAN and Tailnet |
| Uptime Kuma | ✅ | TCP 3001; LAN and Tailnet |
| Grafana | ✅ | TCP 3002; LAN only |
| Public Grafana | ✅ | TCP 3003; LAN only |
| PostgreSQL (TimescaleDB) | ✅ | Internal Docker network |
| Diun | ✅ | Internal Docker network |
| Samba | ✅ | TCP 445; LAN and Tailnet |
| OpenSSH SFTP | ✅ | TCP 22; LAN and Tailnet |
| Node-RED | ✅ | TCP 1880; LAN and Tailnet |
| SSH Login Dashboard | ✅ | Local SSH sessions |

Node-RED is deployed as a shared automation platform. Operational hardening, editor authentication, persistent credential encryption, and the first production flows will be completed with its initial workload.

---

## Operational Scripts

Scripts are stored in:

```text
/srv/scripts
```

Battery forecasting is provided by the Git-managed calculator and systemd units
under `/srv/scripts/home-energy/forecast`. Forecasts are advisory and are
recorded every 15 minutes for calibration and later visualization.

The public data publication layer under `/srv/scripts/home-energy/publication`
copies only approved current values into the two-hour `home_public` bucket.

---

## Architecture Decisions

Architecture decision records are stored in:

```text
/srv/docs/adr
```

Current implemented decisions:

- ADR-013: Grafana as Code
- ADR-014: Battery Forecasting
- ADR-015: Public Data Publication Layer
- ADR-016: LAN-Only Public Grafana
