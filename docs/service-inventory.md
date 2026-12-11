# Service Inventory

This file lists the main services currently deployed on Hana.

| Service | Deployment | Status | Documentation |
|---------|------------|-------|-----------------|
| Homepage | Docker Compose | Active | [services/homepage.md](services/homepage.md) |
| Portainer | Docker Compose | Active | [services/portainer.md](services/portainer.md) |
| Beszel | Docker Compose | Active | [services/beszel.md](services/beszel.md) |
| Uptime Kuma | Docker Compose | Active | [services/uptime-kuma.md](services/uptime-kuma.md) |
| DIUN | Docker Compose | Active | [services/diun.md](services/diun.md) |
| PostgreSQL / TimescaleDB | Docker Compose | Active | [services/postgres.md](services/postgres.md) |
| InfluxDB | Docker Compose | Active | [services/influxdb.md](services/influxdb.md) |
| Grafana | Docker Compose | Active | [services/grafana.md](services/grafana.md) |
| Grafana Public | Docker Compose | Active | [services/grafana-public.md](services/grafana-public.md) |
| Node-RED | Docker Compose | Active | [services/node-red.md](services/node-red.md) |
| Dashboard API | Docker Compose | Active | [services/dashboard-api.md](services/dashboard-api.md) |
| Cloudflared | Docker Compose | Active | [services/cloudflared.md](services/cloudflared.md) |
| Energy Assistant | Docker Compose | Active | [services/energy-assistant.md](services/energy-assistant.md) |
| Ollama | systemd | Active | [services/ollama.md](services/ollama.md) |
| Hana Health API | systemd | Active | [services/hana-api.md](services/hana-api.md) |
| Hana Telegram Bot | systemd | Active | [services/hana-bot.md](services/hana-bot.md) |
| Samba | Host service | Active | [services/samba.md](services/samba.md) |

## Related Host Services

- SFTP: [host/sftp.md](host/sftp.md)
- Samba host configuration: [host/samba.md](host/samba.md)

## Notes

- Services are private by default.
- Public access is limited to deliberately approved endpoints.
- Significant architecture decisions are recorded under `adr/`.

## Last Updated

2026-07-24

## Bichon Email Archive

- Purpose: Searchable email archive and preservation
- Deployment: /srv/compose/bichon
- Data: /srv/data/bichon
- Access: Private Tailscale HTTPS only
- Port: 15630 (localhost Docker binding)
- Homepage: Workspace
- Public exposure: Disabled
- Documentation: [Bichon](services/bichon.md)
- Backup integration: Pending
