# Samba

## Purpose

Provides shared file access for trusted devices over the local network and Tailscale.

## Installation

Installed directly on the Ubuntu host.

## Share

`/srv/shared`

## Access

Authentication is required.

User:

`bodie`

## Clients

- macOS Finder
- Windows Explorer
- Linux SMB clients

## Network Exposure

LAN: Yes

Tailnet: Yes

Public Internet: No

## Authentication

Local Samba user database.

## Firewall

Allowed by UFW.

Not exposed through router port forwarding.

Not exposed through Cloudflare Tunnel.

## Data Location

`/srv/shared`

## Backup

Included in the regular backup strategy.

## Notes

This is the canonical shared storage location for the homelab.

Future services including SFTP, Nextcloud, and Node-RED will access the same directory.
