# Changelog

All notable infrastructure changes to this homelab are documented in this file.

The format is based on Keep a Changelog.

## [Unreleased]

### Added

- Configured Docker Engine global log rotation.
- Created the `/srv/docs` documentation structure.
- Initialized the homelab Git repository.
- Deployed Portainer CE.
- Deployed Homepage.
- Deployed Beszel Hub and Agent.
- Deployed Uptime Kuma.
- Deployed shared PostgreSQL 17.6 using the TimescaleDB 2.22.1 image.
- Added the initial homelab login status script.
- Deployed Samba for shared file access on LAN and Tailnet.
- Completed OpenSSH SFTP service
- Implemented secure chroot under /var/sftp
- Bound /srv/shared into the chroot using a bind mount
- Verified upload functionality
- Preserved Samba compatibility
- Implemented ACLs for the transfer account

## 2026-07-21

- Added ADR-016 for battery forecast validation and accuracy metrics.
- Added one frozen validation prediction per overnight discharge cycle.
- Added seven-day forecast accuracy, mean absolute error, bias, and sample
  count fields.
- Renamed Forecast Confidence to Learning Progress in Grafana.
- Added four forecast-quality cards to the Home Battery Forecast dashboard.
- Updated the Operating Mode query to return the latest string value reliably.

## 2026-07-24

### Added

- Deployed Cloudflared tunnel service.
- Added Dashboard API Compose project.
- Deployed Energy Assistant service.
- Installed Ollama as a host AI service.
- Began documentation refresh to reflect current platform architecture.

