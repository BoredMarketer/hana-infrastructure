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
