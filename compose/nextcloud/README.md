# Nextcloud

Private file storage and personal productivity platform hosted on Hana.

## Architecture

- Nextcloud Apache container
- Dedicated Nextcloud cron container
- Redis cache and transactional file-locking container
- Existing shared PostgreSQL 17 service
- Existing Cloudflare Tunnel
- External Docker network: `homelab`

## Access

Public hostname:

    https://cloud.ikabbod.com

Local validation endpoint on Hana:

    http://127.0.0.1:8093

No router ports are opened.

## Persistent data

    /srv/data/nextcloud/app
    /srv/data/nextcloud/data
    /srv/data/nextcloud/redis

The future storage disk can be mounted at:

    /srv/data/nextcloud/data

without changing Nextcloud's internal data path.

## Credentials

Runtime credentials are stored in:

    /srv/compose/nextcloud/.env

This file is root-owned, mode 0600, and must not be committed to Git.

## Operations

Validate configuration:

    sudo docker compose config --quiet

Start or reconcile:

    sudo docker compose up -d

Check status:

    sudo docker compose ps

Review logs:

    sudo docker compose logs --tail=200

Run OCC:

    sudo docker compose exec --user www-data nextcloud php occ status

Update images:

    sudo docker compose pull
    sudo docker compose up -d

## Initial application scope

- Files
- Calendar
- Contacts
- Tasks
- Notes
- Deck
- Collectives

Windows and macOS may use the browser without installing a desktop client.
Phones and tablets may use the official Nextcloud app.

## Storage policy

The initial user quota target is 100 GB. This is an application quota rather
than a dedicated 100 GB filesystem partition.

## Backups

Backups will be implemented after the initial migration workflow is stable.
The backup design must include:

- PostgreSQL database dumps
- Nextcloud configuration and application state
- User data
- Restore testing
