# Firewall Policy

## Philosophy

Services are exposed according to their intended use.

## Exposure Classes

### Local

Accessible only on the local network.

### Private

Accessible from:

- Local network
- Tailnet

Never publicly exposed.

### Public

Accessible only through Cloudflare Tunnel.

## Current Rules

| Service | LAN | Tailnet | Public |
|----------|:---:|:-------:|:------:|
| SSH | ✅ | ✅ | ❌ |
| Samba | ✅ | ✅ | ❌ |
| Portainer | ❌ | ✅ | ❌ |
| Beszel | ❌ | ✅ | ❌ |
| Homepage | ✅ | ✅ | Planned |
| PostgreSQL | ❌ | ❌ | ❌ |

## Notes

Samba is intentionally **not** exposed using router port forwarding.

Samba is intentionally **not** published through Cloudflare Tunnel.

Remote file access outside the LAN is provided through Tailscale.
