# Bichon Email Archive

## Overview

Bichon provides a searchable local email archive on Hana.
The archive is intended for long-term email preservation
and retrieval.

Deployment date: 2026-12-10
Edition: Community
Installed application version: 2.4.8

## Deployment

- Container: bichon
- Compose: /srv/compose/bichon/compose.yml
- Environment: /srv/compose/bichon/.env
- Persistent data: /srv/data/bichon
- Container data mount: /data
- Host binding: 127.0.0.1:15630
- Image: rustmailer/bichon
- Image pinned by immutable SHA-256 digest
- Environment file must remain excluded from Git.

## Email configuration

- Provider: Gmail
- IMAP server: imap.gmail.com
- IMAP port: 993
- Encryption: SSL/TLS
- Authentication: Google app password
- Synchronization interval: 15 minutes
- Retention: Keep everything
- Source cleanup: Disabled

Credentials are intentionally excluded from documentation.

## Access

Private Tailscale HTTPS endpoint:

https://hana.tail493546.ts.net:15630

Homepage category: Workspace
Homepage entry: Bichon

The service is not exposed through Cloudflare.
Do not enable Tailscale Funnel, public port forwarding,
or unrestricted Docker port bindings without approval.

## Tailscale configuration

To recreate the private endpoint:

    sudo tailscale serve --bg --https=15630 http://127.0.0.1:15630

To inspect:

    sudo tailscale serve status

To remove only the Bichon endpoint:

    sudo tailscale serve --https=15630 off

Preserve other Tailscale Serve endpoints.

## Administration

Check container status:

    sudo docker ps --filter name=bichon

Check archive storage:

    sudo du -sh /srv/data/bichon

Validate Compose configuration:

    cd /srv/compose/bichon
    sudo docker compose config --quiet

Do not run source cleanup without explicit approval.

## Backup and recovery

Required backup scope:

- /srv/data/bichon
- /srv/compose/bichon/compose.yml
- /srv/compose/bichon/.env

Environment secrets must be stored only in protected,
encrypted backups.

An application-consistent backup procedure is required.
Until an online backup method is validated, use a clean
container shutdown before copying persistent data.

Restic integration: Pending.
Backup restoration verification: Pending.

Git is not a substitute for email archive backups.

## Verification

- Container health: Passed
- Gmail authentication: Passed
- Initial synchronization: Passed
- Email search: Passed
- Attachment retrieval: Passed
- Tailscale access configuration: Passed
- Homepage shortcut visibility: Passed
- Full mailbox synchronization: Pending verification
- Retention after source deletion: Pending verification
- Uptime Kuma monitoring: Passed
- Backup restoration: Pending


## Monitoring Configuration

- Monitor: Bichon
- Type: Docker Container
- Container name: bichon
- Docker Host: Hana Docker
- Status: Operational
- Verified: 2026-12-11

Monitoring uses the restricted Docker socket proxy.
No additional public ports are required.

See [Uptime Kuma](uptime-kuma.md) for configuration details.
