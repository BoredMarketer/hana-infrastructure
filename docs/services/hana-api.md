# Hana Health API

## Purpose

Provides summarized host, container, and energy-system health for Homepage and internal services.

## Deployment

- Script: `/srv/scripts/hana-api.py`
- Health check: `/srv/scripts/healthcheck.sh`
- Service: `hana-api.service`
- Legacy disabled service: `hana-health-api.service`

## Operations

```bash
systemctl status hana-api.service
journalctl -u hana-api.service --since "1 hour ago"
sudo systemctl restart hana-api.service
sudo /srv/scripts/healthcheck.sh
```

## Backup

Back up the scripts and `/etc/systemd/system/hana-api.service`.

## Known Issue

The disabled legacy `hana-health-api.service` remains installed and should be reviewed before removal.

## Last Updated

2026-07-24
