# Cloudflared

## Purpose

Provides the outbound Cloudflare Tunnel used to publish approved Hana services without opening inbound router ports.

## Deployment

- Compose: `/srv/compose/cloudflared`
- Container: `cloudflared`
- Network: `homelab`

## Operations

```bash
cd /srv/compose/cloudflared
sudo docker compose ps
sudo docker compose logs --tail=200
sudo docker compose restart
```

## Security

Keep tunnel credentials outside Git. Publish only deliberately approved services.

## Backup

Back up `/srv/compose/cloudflared` and securely preserve tunnel credentials.

## Last Updated

2026-07-24
